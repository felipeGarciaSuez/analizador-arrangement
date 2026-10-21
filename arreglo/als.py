"""Lector de proyectos de Ableton Live (.als): pistas, clips del arrangement, locators, automatizaciones
y densidad de notas MIDI. Da el mapa EXACTO de qué entra y qué sale en cada compás (4/4)."""
from __future__ import annotations

import gzip
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

ROLES = [
    ("kick", r"kick|bombo|\bkik\b|\bbd\b"),
    ("bajo", r"bass|bajo|\bsub\b|808|reese"),
    ("clap/snare", r"clap|snare|caja|\brim|snr"),
    ("tops", r"hat|\bhh\b|shaker|ride|cymbal|\btop|tamb|crash"),
    ("percusión", r"perc|tom|conga|bongo|cowbell|block|shaker"),
    ("voz", r"vox|vocal|voz|acap|chant|choir|voice|\bvo\b"),
    ("fx", r"\bfx\b|riser|rise|sweep|noise|impact|downlift|uplift|white|reverse|\brev\b|whoosh|sub ?drop|boom|siren|atmos|ambien"),
    ("hook/synth", r"lead|synth|stab|chord|pad|keys|piano|arp|pluck|hook|organ|horn|bell|melod|sd\b|string"),
    ("batería", r"drum|beat|loop|groove|bater"),
]
ORDEN_ROLES = ["kick", "bajo", "clap/snare", "tops", "percusión", "batería", "voz", "hook/synth", "fx", "otro", "grupo"]


def _v(e, path, default=None):
    x = e.find(path)
    return x.get("Value") if x is not None else default


def rol_de(nombre: str) -> str:
    n = nombre.lower()
    for rol, pat in ROLES:
        if re.search(pat, n):
            return rol
    return "otro"


def _nombre_dispositivo(dev: ET.Element) -> str:
    user = _v(dev, "UserName", "") or ""
    if dev.tag == "PluginDevice":
        nm = _v(dev, "PluginDesc/VstPluginInfo/PlugName") or _v(dev, "PluginDesc/Vst3PluginInfo/Name") or \
            _v(dev, "PluginDesc/AuPluginInfo/Name") or "Plugin"
        return user or nm
    return user or dev.tag


def _indice_parametros(track: ET.Element, returns: list[str]) -> dict[str, dict]:
    """PointeeId → {parametro, dispositivo} buscando los AutomationTarget dentro de la pista."""
    parent = {c: p for p in track.iter() for c in p}
    nombres = {}  # dispositivo → nombre (un plugin tiene cientos de parámetros)
    idx = {}
    for at in track.iter("AutomationTarget"):
        pid = at.get("Id")
        param = parent.get(at)
        if param is None or pid is None:
            continue
        nombre = param.tag
        if nombre in ("ParameterValue",):
            pp = parent.get(param)
            if pp is not None:
                nombre = _v(pp, "ParameterName", pp.tag)
                param = pp
        disp = None
        cur = param
        while cur is not None:
            p = parent.get(cur)
            if p is not None and p.tag == "Devices":
                if cur not in nombres:
                    nombres[cur] = _nombre_dispositivo(cur)
                disp = nombres[cur]
                break
            if cur.tag == "Mixer":
                disp = "Mixer"
                break
            cur = p
        if nombre == "Send":
            holders = [h for h in track.iter("TrackSendHolder")]
            for i, h in enumerate(holders):
                if any(x is at for x in h.iter("AutomationTarget")):
                    nombre = f"Send {chr(65 + i)}" + (f" ({returns[i]})" if i < len(returns) else "")
                    break
        if nombre == "Speaker":
            nombre = "Track on/off (mute)"
        idx[pid] = {"parametro": nombre, "dispositivo": disp or "?"}
    return idx


def _movimientos(puntos: list[tuple[float, float]], beats_por_compas: float) -> list[dict]:
    """Simplifica una curva en rampas (sube/baja) relevantes."""
    pts = sorted(puntos)
    if len(pts) < 2:
        return []
    vals = np.array([v for _, v in pts])
    rango = float(vals.max() - vals.min()) or 1.0
    movs = []
    i = 0
    while i < len(pts) - 1:
        t0, v0 = pts[i]
        j = i
        signo = 0
        while j + 1 < len(pts):
            d = pts[j + 1][1] - pts[j][1]
            s = int(np.sign(d)) if abs(d) > 1e-9 else 0
            if s == 0 and signo == 0:
                j += 1
                t0, v0 = pts[j]
                i = j
                continue
            if s == 0 or (signo != 0 and s != signo):
                break
            signo = s
            j += 1
        if j > i:
            t1, v1 = pts[j]
            if abs(v1 - v0) >= 0.15 * rango:
                movs.append({"desde": round(t0 / beats_por_compas + 1, 2), "hasta": round(t1 / beats_por_compas + 1, 2),
                             "de": round(v0, 4), "a": round(v1, 4), "direccion": "sube" if v1 > v0 else "baja"})
            i = j
        else:
            i += 1
    return movs


def _tramos_bool(puntos: list[tuple[float, float]], inicial: float | None, bpc: float) -> list[list[float]]:
    """Tramos [desde, hasta) en compases donde un parámetro on/off está encendido (semántica de escalón:
    en un mismo instante manda el último punto)."""
    tramos = []
    estado = bool(inicial) if inicial is not None else False
    desde = 0.0 if estado else None
    for tm, v in puntos:  # orden del archivo = orden temporal
        nuevo = v >= 0.5
        if nuevo and not estado:
            desde = tm
        elif estado and not nuevo and desde is not None:
            if tm > desde:
                tramos.append([round(desde / bpc + 1, 2), round(tm / bpc + 1, 2)])
            desde = None
        estado = nuevo
    if estado and desde is not None:
        tramos.append([round(desde / bpc + 1, 2), None])
    return tramos


def _notas(clip: ET.Element) -> list[tuple[float, float]]:
    out = []
    for ev in clip.iter("MidiNoteEvent"):
        if ev.get("IsEnabled", "true") == "false":
            continue
        out.append((float(ev.get("Time", 0)), float(ev.get("Velocity", 100))))
    return out


def _posiciones_notas(clip: ET.Element, ini: float, fin: float) -> list[float]:
    notas = _notas(clip)
    if not notas:
        return []
    ls = float(_v(clip, "Loop/LoopStart", 0))
    le = float(_v(clip, "Loop/LoopEnd", 0))
    on = _v(clip, "Loop/LoopOn", "false") == "true"
    psi = ls + float(_v(clip, "Loop/StartRelative", 0))
    pos = []
    L = le - ls
    for t, _ in notas:
        if on and L > 0:
            if not (ls <= t < le):
                continue
            off = (t - psi) % L
            p = ini + off
            while p < fin:
                pos.append(p)
                p += L
        else:
            p = ini + (t - psi)
            if ini <= p < fin:
                pos.append(p)
    return pos


def leer(path: str | Path) -> dict:
    path = Path(path)
    raiz = ET.fromstring(gzip.open(path).read())
    ls = raiz.find("LiveSet")
    main = ls.find("MainTrack")
    if main is None:
        main = ls.find("MasterTrack")
    tempo = float(_v(main, "DeviceChain/Mixer/Tempo/Manual", 120)) if main is not None else 120.0
    bpc = 4.0  # beats por compás (se asume 4/4)
    tracks_xml = list(ls.find("Tracks"))
    returns = [_v(t, "Name/EffectiveName", "") for t in tracks_xml if t.tag == "ReturnTrack"]
    grupos = {t.get("Id"): _v(t, "Name/EffectiveName", "") for t in tracks_xml if t.tag == "GroupTrack"}

    pistas = []
    fin_max = 0.0
    for t in tracks_xml:
        nombre = _v(t, "Name/EffectiveName", "") or _v(t, "Name/UserName", "") or t.tag
        tipo = {"MidiTrack": "midi", "AudioTrack": "audio", "GroupTrack": "grupo", "ReturnTrack": "return"}.get(t.tag, t.tag)
        gid = _v(t, "TrackGroupId", "-1")
        clips = []
        notas_pos = []
        for ruta in ("DeviceChain/MainSequencer/ClipTimeable/ArrangerAutomation/Events",
                     "DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events"):
            ev = t.find(ruta)
            if ev is None:
                continue
            for c in ev:
                if c.tag not in ("MidiClip", "AudioClip"):
                    continue
                if _v(c, "Disabled", "false") == "true":
                    continue
                ini = float(_v(c, "CurrentStart", c.get("Time", 0)))
                fin = float(_v(c, "CurrentEnd", ini))
                nom = _v(c, "Name", "") or (_v(c, "SampleRef/FileRef/Name", "") if c.tag == "AudioClip" else "")
                clips.append({"inicio": round(ini / bpc + 1, 3), "fin": round(fin / bpc + 1, 3), "nombre": nom})
                fin_max = max(fin_max, fin)
                if c.tag == "MidiClip":
                    notas_pos += _posiciones_notas(c, ini, fin)
        idx = _indice_parametros(t, returns)
        autos = []
        for env in t.iter("AutomationEnvelope"):
            pid = _v(env, "EnvelopeTarget/PointeeId")
            pts = []
            es_bool = False
            inicial = None
            for fe in env.iter():
                if fe.tag in ("FloatEvent", "BoolEvent", "EnumEvent"):
                    es_bool = es_bool or fe.tag == "BoolEvent"
                    tm = float(fe.get("Time", 0))
                    val = fe.get("Value")
                    v = 1.0 if val == "true" else 0.0 if val == "false" else float(val)
                    if tm < -1000:
                        inicial = v
                        continue
                    pts.append((tm, v))
            if len(pts) < 2:
                continue
            info = idx.get(pid, {"parametro": f"parámetro {pid}", "dispositivo": "?"})
            vals = [v for _, v in pts]
            if max(vals) - min(vals) < 1e-9:
                continue
            fin_max = max(fin_max, max(tm for tm, _ in pts))
            a = {**info, "min": round(min(vals), 4), "max": round(max(vals), 4),
                 "desde": round(min(tm for tm, _ in pts) / bpc + 1, 2),
                 "hasta": round(max(tm for tm, _ in pts) / bpc + 1, 2)}
            if es_bool:
                # On/off: el valor se mantiene (escalón) hasta el próximo punto → tramos encendidos.
                a["tipo"] = "on/off"
                a["encendido"] = _tramos_bool(pts, inicial, bpc)
                a["movimientos"] = [{"desde": d, "hasta": h, "de": 0, "a": 1, "direccion": "encendido"}
                                    for d, h in a["encendido"]]
            else:
                a["movimientos"] = _movimientos(pts, bpc)
            autos.append(a)
        mute = _v(t, "DeviceChain/Mixer/Speaker/Manual", "true") == "false"
        rol = "grupo" if tipo == "grupo" else rol_de(nombre)
        if rol == "otro" and tipo == "midi" and t.find(".//DrumGroupDevice") is not None:
            rol = "batería"  # tiene un Drum Rack
        pistas.append({"nombre": nombre, "tipo": tipo, "grupo": grupos.get(gid, ""), "rol": rol,
                       "silenciada": mute, "clips": clips, "automatizaciones": autos, "_notas": notas_pos})

    n = int(np.ceil(fin_max / bpc)) if fin_max > 0 else 1
    for p in pistas:
        act = np.zeros(n, bool)
        for c in p["clips"]:
            a, b = int(np.floor(c["inicio"] - 1 + 1e-6)), int(np.ceil(c["fin"] - 1 - 1e-6))
            act[max(0, a):min(n, b)] = True
        p["activo"] = [bool(v) for v in act]
        if p["_notas"]:
            cnt = np.zeros(n, int)
            for pos in p["_notas"]:
                k = int(pos // bpc)
                if 0 <= k < n:
                    cnt[k] += 1
            p["notas_por_compas"] = cnt.tolist()
        del p["_notas"]

    locs = []
    for l in ls.findall("Locators/Locators/Locator"):
        locs.append({"compas": round(float(_v(l, "Time", 0)) / bpc + 1, 2), "nombre": _v(l, "Name", "")})
    locs.sort(key=lambda x: x["compas"])

    reales = [p for p in pistas if p["tipo"] in ("midi", "audio") and not p["silenciada"]]
    eventos = []
    for k in range(n):
        entran = [p["nombre"] for p in reales if p["activo"][k] and (k == 0 or not p["activo"][k - 1])]
        salen = [p["nombre"] for p in reales if not p["activo"][k] and k > 0 and p["activo"][k - 1]]
        if entran or salen:
            eventos.append({"compas": k + 1, "entran": entran, "salen": salen})
    rolls = []
    for p in reales:
        npc = p.get("notas_por_compas")
        if not npc or p["rol"] not in ("clap/snare", "kick", "percusión", "tops", "batería", "fx"):
            continue
        base = np.median([v for v in npc if v > 0]) if any(npc) else 0
        for k, v in enumerate(npc):
            if base and v >= max(8, 2.5 * base):
                rolls.append({"compas": k + 1, "pista": p["nombre"], "notas": int(v)})
    return {"archivo": str(path), "nombre": path.stem, "tempo": tempo, "beats_por_compas": bpc, "n_compases": n,
            "locators": locs, "pistas": pistas, "eventos": eventos, "densidad_alta": rolls,
            "nota": "Compases calculados asumiendo 4/4. Clips desactivados y take lanes no se cuentan."}


CLAVES_ARRANGEMENT = ("freq", "cutoff", "filter", "volume", "gain", "send", "drywet", "dry/wet", "reverb", "delay",
                      "feedback", "decay", "width", "pan", "resonance", "on/off", "mute", "pitch", "transpose", "speaker")


def _relevancia(a: dict) -> int:
    txt = f"{a['parametro']} {a['dispositivo']}".lower()
    return sum(1 for k in CLAVES_ARRANGEMENT if k in txt)


def _carril(vals: list[bool], n: int, autos: list[dict], npc: list[int] | None, es_return: bool = False) -> str:
    marca_auto = np.zeros(n, bool)
    for a in autos:
        for m in a["movimientos"]:
            hasta = m["hasta"] if m["hasta"] is not None else n + 1  # encendido hasta el final
            for k in range(int(m["desde"]) - 1, int(np.ceil(hasta)) - 1):
                if 0 <= k < n:
                    marca_auto[k] = True
    s = ""
    for k in range(n):
        if vals[k]:
            ch = "▓" if marca_auto[k] else "█"
            if npc and npc[k] >= 16:
                ch = "R"
        else:
            # sin clip una automatización no suena (salvo en returns: reverb/delay throws)
            ch = "~" if (marca_auto[k] and es_return) else "·"
        s += ch
        if k % 8 == 7:
            s += " "
    return s.rstrip()


def markdown(res: dict) -> str:
    n = res["n_compases"]
    seg_c = 60.0 / res["tempo"] * res["beats_por_compas"]
    out = [f"# Proyecto Ableton — {res['nombre']}", "",
           f"- Tempo **{res['tempo']} BPM** · **{n} compases** (≈ {int(n * seg_c // 60)}:{int(n * seg_c % 60):02d}) · {res['nota']}",
           ""]
    if res["locators"]:
        out += ["## Locators (secciones marcadas en el proyecto)", ""]
        out += [f"- c. {l['compas']:g}: **{l['nombre']}**" for l in res["locators"]]
        out.append("")
    out += ["## Mapa de pistas (1 carácter = 1 compás, grupos de 8)", "",
            "█ clip sonando · ▓ sonando con automatización moviéndose · R densidad de notas alta (≥16 por compás, redoble) · "
            "~ automatización sin clip · · silencio", "", "```text"]
    regla = "".join(f"{g + 1:<9}" for g in range(0, n, 8))
    ancho = max([len(p["nombre"]) for p in res["pistas"]] + [10])
    ancho = min(ancho, 26)
    out.append(f"{'compás':<{ancho}} {'rol':<11} {regla}")
    pistas = sorted([p for p in res["pistas"] if p["tipo"] in ("midi", "audio", "return")],
                    key=lambda p: (ORDEN_ROLES.index(p["rol"]) if p["rol"] in ORDEN_ROLES else 99))
    for p in pistas:
        nom = (p["nombre"][:ancho - 1] + "…") if len(p["nombre"]) > ancho else p["nombre"]
        if p["silenciada"]:
            nom = (nom[:ancho - 4] + " [M]")
        out.append(f"{nom:<{ancho}} {p['rol']:<11} "
                   f"{_carril(p['activo'], n, p['automatizaciones'], p.get('notas_por_compas'), p['tipo'] == 'return')}")
    out += ["```", ""]
    out += ["## Qué entra y qué sale (por compás)", "", "| Compás | Entran | Salen |", "|---|---|---|"]
    for e in res["eventos"]:
        out.append(f"| {e['compas']} | {', '.join(e['entran']) or '—'} | {', '.join(e['salen']) or '—'} |")
    out.append("")
    out += ["## Automatizaciones (movimientos relevantes)", "",
            "Primero las que suelen ser de arrangement (filtros, volumen, sends, dry/wet, reverb/delay); "
            "el resto se resume. Todo el detalle está en `als.json`.", ""]
    for p in res["pistas"]:
        autos = sorted(p["automatizaciones"], key=lambda a: -_relevancia(a))
        resto = [a for a in autos if _relevancia(a) == 0]
        for a in [a for a in autos if _relevancia(a) > 0]:
            if a.get("tipo") == "on/off":
                tr = ", ".join(f"c. {d:g}–{h:g}" if h is not None else f"desde c. {d:g}" for d, h in a["encendido"])
                out.append(f"- **{p['nombre']}** · {a['dispositivo']} · {a['parametro']} (on/off): encendido en {tr or '—'}")
                continue
            movs = "; ".join(f"c. {m['desde']:g}→{m['hasta']:g} {m['direccion']} {m['de']:g}→{m['a']:g}"
                             for m in a["movimientos"][:8])
            mas = f" (+{len(a['movimientos']) - 8} más)" if len(a["movimientos"]) > 8 else ""
            out.append(f"- **{p['nombre']}** · {a['dispositivo']} · {a['parametro']} [{a['min']:g}…{a['max']:g}]: "
                       f"{movs or 'cambios chicos'}{mas}")
        if resto:
            out.append(f"- **{p['nombre']}**: además {len(resto)} automatizaciones de otros parámetros "
                       f"({', '.join(sorted({a['parametro'] for a in resto})[:6])}{'…' if len(resto) > 6 else ''})")
    out.append("")
    if res["densidad_alta"]:
        out += ["## Compases con densidad de notas alta (posibles rolls/fills)", ""]
        out += [f"- c. {r['compas']}: {r['pista']} ({r['notas']} notas)" for r in res["densidad_alta"]]
        out.append("")
    return "\n".join(out) + "\n"


def resumen(res: dict) -> str:
    reales = [p for p in res["pistas"] if p["tipo"] in ("midi", "audio")]
    lin = [f"{res['nombre']}: {res['tempo']} BPM, {res['n_compases']} compases, {len(reales)} pistas, "
           f"{sum(len(p['automatizaciones']) for p in res['pistas'])} automatizaciones, {len(res['locators'])} locators"]
    for l in res["locators"]:
        lin.append(f"  c.{l['compas']:>6g}  {l['nombre']}")
    return "\n".join(lin)
