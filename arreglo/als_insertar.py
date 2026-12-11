"""Agrega pistas nuevas a una COPIA de un proyecto de Ableton (.als).

El proyecto original no se toca: se escribe otro .als al lado. Cada pista nueva se clona de una pista existente
(audio: se le sacan dispositivos, clips y automatizaciones; MIDI: se conserva el instrumento, salvo
"sin_dispositivos") y va al final, antes de las returns. Los samples se copian a <proyecto>/Samples/<carpeta> y se
referencian relativos al proyecto, igual que los que Ableton consolida.

Uso normal: MARCADORES. Una pista por elemento que falta, con el nombre del elemento, y clips de silencio
en cada lugar donde va, con el nombre diciendo qué hace ahí. El productor busca el sample y lo pone encima. Un clip de audio sin
"archivo" es un marcador; una pista MIDI "sin_dispositivos" lleva la idea rítmica sin instrumento.

Spec (JSON):
{
  "salida": "mi track + mapeo.als",
  "carpeta_samples": "Marcadores (Claude)",
  "color": 13,
  "pistas": [
    {"nombre": "FALTA · percusión que contesta", "tipo": "audio",
     "clips": [{"en": "42.2", "hasta": "42.3", "nombre": "contesta al chop · beat 2"}]},
    {"nombre": "FALTA · synth que contesta", "tipo": "midi", "sin_dispositivos": true,
     "clips": [{"desde": "66.1", "hasta": "67.1", "nombre": "idea: 1& · 2e · 2a",
                "notas": [["66.1.3", 0.25, 46, 100], ...]}]},
    {"nombre": "NUEVO · crash", "tipo": "audio", "fader_db": -6, "warp": "beats",
     "clips": [{"archivo": "ruta.wav", "en": "33.1", "ganancia_db": -3, "nombre": "crash"}]},
    {"nombre": "NUEVO · SYNTH respuesta", "tipo": "midi", "plantilla": "SYNTH", "plantilla_indice": 1,
     "clips": [{"desde": "65.1", "hasta": "73.1", "nombre": "respuesta", "notas": [...]}]}
  ]
}
Posiciones: "compás.beat.16avo" (1-based), o un número sin comillas con la fracción de compás (33.75 = compás 33,
beat 4; entre comillas, "33.75" sería beat 75).
Un marcador dura de "en" a "hasta" (o "largo_beats"; por defecto 1 beat).

Localizadores: "localizadores": [{"en": "24.1", "nombre": "DROP · entra el 808"}] agrega locators al arrangement
(con o sin pistas). Los que el proyecto ya tiene no se tocan.
"""
from __future__ import annotations

import copy
import gzip
import json
import os
import re
import shutil
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

BPC = 4.0


def pos_beats(p, bpm_bar: float = BPC) -> float:
    """'33.1' / '33.4.3' / 33.0 -> beats desde el inicio del arrangement (compás 1 = beat 0)."""
    if isinstance(p, (int, float)):
        return (float(p) - 1) * bpm_bar
    partes = [float(x) for x in str(p).split(".")]
    compas = partes[0]
    beat = partes[1] if len(partes) > 1 else 1
    sem = partes[2] if len(partes) > 2 else 1
    return (compas - 1) * bpm_bar + (beat - 1) + (sem - 1) * 0.25


def _v(e, path, val=None):
    x = e.find(path)
    if x is None:
        return None
    if val is not None:
        x.set("Value", str(val))
    return x.get("Value")


def escribir_als(root, destino: Path):
    """Escribe el .als como lo escribe Live: CRLF y comillas simples en los valores que tienen comillas dobles. Leído
    y escrito sin cambios, sale idéntico byte a byte (verificado con un .als de Live 12.3)."""
    def comillas(m):
        val = m.group(2)
        return m.group(0) if "'" in val else f" {m.group(1)}='" + val.replace("&quot;", '"') + "'"
    txt = re.sub(r' ([\w:.-]+)="([^"]*&quot;[^"]*)"', comillas, ET.tostring(root, encoding="unicode"))
    datos = ('<?xml version="1.0" encoding="UTF-8"?>\n' + txt + "\n").replace("\n", "\r\n").encode("utf-8")
    with gzip.open(destino, "wb") as f:
        f.write(datos)


def _nombre(t) -> str:
    return _v(t, "Name/EffectiveName") or ""


def _es_pointee(el) -> bool:
    # Comparten el espacio de ids de LiveSet/NextPointeeId (verificado en un .als de Live 12.3).
    return el.tag == "Pointee" or el.tag.endswith("Target") or el.tag.startswith("ControllerTargets")


def _renumerar(track, siguiente: int) -> int:
    """Ids únicos para todo lo automatizable del clon; actualiza los PointeeId de sus envolventes."""
    mapa = {}
    for el in track.iter():
        if "Id" in el.attrib and _es_pointee(el):
            viejo = el.get("Id")
            mapa[viejo] = str(siguiente)
            el.set("Id", str(siguiente))
            siguiente += 1
    for env in track.iter("EnvelopeTarget"):
        pid = env.find("PointeeId")
        if pid is not None and pid.get("Value") in mapa:
            pid.set("Value", mapa[pid.get("Value")])
    return siguiente


def _wav_info(path: Path) -> tuple[int, int]:
    """(frames, sample rate) leyendo los chunks RIFF: sirve para PCM y para float32 (que `wave` no abre)."""
    with open(path, "rb") as f:
        if f.read(4) != b"RIFF":
            raise ValueError(f"{path.name} no es un WAV")
        f.read(4)
        if f.read(4) != b"WAVE":
            raise ValueError(f"{path.name} no es un WAV")
        sr = align = None
        while True:
            head = f.read(8)
            if len(head) < 8:
                break
            cid, size = head[:4], struct.unpack("<I", head[4:])[0]
            if cid == b"fmt ":
                fmt = f.read(size)
                sr = struct.unpack("<I", fmt[4:8])[0]
                align = struct.unpack("<H", fmt[12:14])[0]
                if size % 2:
                    f.read(1)
            elif cid == b"data":
                if sr is None:
                    break
                return size // align, sr
            else:
                f.seek(size + (size % 2), 1)
    raise ValueError(f"No pude leer el formato de {path.name}")


def _limpiar_track(t, sacar_dispositivos: bool):
    t.find("AutomationEnvelopes/Envelopes").clear()
    dc = t.find("DeviceChain")
    if sacar_dispositivos:
        dc.find("DeviceChain/Devices").clear()
        lanes = dc.find("AutomationLanes/AutomationLanes")
        for lane in lanes:
            _v(lane, "SelectedDevice", 0)
            _v(lane, "SelectedEnvelope", 0)
    ms = dc.find("MainSequencer")
    for path in ("Sample/ArrangerAutomation/Events", "ClipTimeable/ArrangerAutomation/Events"):
        e = ms.find(path)
        if e is not None:
            e.clear()
    for slot in ms.find("ClipSlotList"):
        val = slot.find("ClipSlot/Value")
        if val is not None:
            val.clear()
    tl = t.find("TakeLanes/TakeLanes")
    if tl is not None:
        tl.clear()
    fs = dc.find("FreezeSequencer")
    if fs is not None:
        for e in fs.iter("Events"):
            e.clear()
        for slot in fs.iter("ClipSlot"):
            val = slot.find("Value")
            if val is not None:
                val.clear()


def _nombrar(t, nombre: str, color: int | None):
    _v(t, "Name/EffectiveName", nombre)
    _v(t, "Name/UserName", nombre)
    _v(t, "Name/MemorizedFirstClipName", "")
    if color is not None:
        _v(t, "Color", color)


def _silencio(carpeta: Path, bpm: float) -> Path:
    """WAV de silencio de 1 compás (16 bit, mono) para los clips marcadores; se loopea al largo de cada marcador."""
    p = carpeta / "marcador_silencio.wav"
    if not p.exists():
        sr = 44100
        n = int(round(4 * 60.0 / bpm * sr))
        data = b"\x00\x00" * n
        hdr = (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE" + b"fmt " +
               struct.pack("<IHHIIHH", 16, 1, 1, sr, sr * 2, 2, 16) + b"data" + struct.pack("<I", len(data)))
        p.write_bytes(hdr + data)
    return p


def _clip_audio(plantilla, idx: int, inicio: float, archivo: Path, rel: str, info, cfg: dict, color):
    frames, sr = info
    dur_s = frames / sr
    dur_b = dur_s / (60.0 / cfg["_bpm"])
    marcador = cfg.get("_marcador", False)
    largo = dur_b
    if marcador:
        largo = float(cfg.get("largo_beats") or (pos_beats(cfg["hasta"]) - inicio if cfg.get("hasta") else 1.0))
    elif cfg.get("largo_beats"):
        largo = min(largo, float(cfg["largo_beats"]))
    lazo = dur_b if marcador else largo  # el marcador loopea su compás de silencio hasta cubrir el largo
    c = copy.deepcopy(plantilla)
    c.set("Id", str(idx))
    c.set("Time", f"{inicio:g}")
    _v(c, "CurrentStart", f"{inicio:g}")
    _v(c, "CurrentEnd", f"{inicio + largo:.6f}")
    _v(c, "Loop/LoopStart", 0)
    _v(c, "Loop/LoopEnd", f"{lazo:.6f}")
    _v(c, "Loop/StartRelative", 0)
    _v(c, "Loop/LoopOn", "true" if marcador else "false")
    _v(c, "Loop/OutMarker", f"{lazo:.6f}")
    _v(c, "Loop/HiddenLoopStart", 0)
    _v(c, "Loop/HiddenLoopEnd", f"{lazo:.6f}")
    _v(c, "Name", cfg.get("nombre") or archivo.stem)
    if color is not None:
        _v(c, "Color", color)
    _v(c, "Disabled", "false")
    _v(c, "ScrollerTimePreserver/LeftTime", 0)
    _v(c, "ScrollerTimePreserver/RightTime", f"{largo:.6f}")
    sref = c.find("SampleRef")
    fr = sref.find("FileRef")
    _v(fr, "RelativePathType", 3)
    _v(fr, "RelativePath", rel)
    _v(fr, "Path", str(archivo).replace("\\", "/"))
    _v(fr, "Type", 1)
    _v(fr, "OriginalFileSize", 0)
    _v(fr, "OriginalCrc", 0)
    _v(fr, "SourceHint", "")
    _v(sref, "LastModDate", int(os.path.getmtime(archivo)))
    sc = sref.find("SourceContext")
    if sc is not None:
        sc.clear()
    _v(sref, "DefaultDuration", frames)
    _v(sref, "DefaultSampleRate", sr)
    _v(sref, "SamplesToAutoWarp", 0)
    _v(c, "IsWarped", "true")
    _v(c, "WarpMode", {"beats": 0, "tones": 1, "texture": 2, "repitch": 3, "complex": 4}.get(cfg.get("warp", "beats"), 0))
    _v(c, "PitchCoarse", 0)
    _v(c, "PitchFine", 0)
    _v(c, "SampleVolume", f"{10 ** (cfg.get('ganancia_db', 0) / 20):.6f}")
    wms = c.find("WarpMarkers")
    wms.clear()
    for i, (s, b) in enumerate([(0.0, 0.0), (dur_s, dur_s / (60.0 / cfg["_bpm"]))]):
        ET.SubElement(wms, "WarpMarker", {"Id": str(i), "SecTime": repr(s), "BeatTime": repr(b)})
    for tag in ("SavedWarpMarkersForStretched",):
        e = c.find(tag)
        if e is not None:
            e.clear()
    return c


def _clip_midi(plantilla, idx: int, cfg: dict, color):
    ini, fin = pos_beats(cfg["desde"]), pos_beats(cfg["hasta"])
    largo = fin - ini
    c = copy.deepcopy(plantilla)
    c.set("Id", str(idx))
    c.set("Time", f"{ini:g}")
    _v(c, "CurrentStart", f"{ini:g}")
    _v(c, "CurrentEnd", f"{fin:g}")
    _v(c, "Loop/LoopStart", 0)
    _v(c, "Loop/LoopEnd", f"{largo:g}")
    _v(c, "Loop/StartRelative", 0)
    _v(c, "Loop/LoopOn", "false")
    _v(c, "Loop/OutMarker", f"{largo:g}")
    _v(c, "Loop/HiddenLoopStart", 0)
    _v(c, "Loop/HiddenLoopEnd", f"{largo:g}")
    _v(c, "Name", cfg.get("nombre", ""))
    if color is not None:
        _v(c, "Color", color)
    _v(c, "Disabled", "false")
    _v(c, "ScrollerTimePreserver/LeftTime", 0)
    _v(c, "ScrollerTimePreserver/RightTime", f"{largo:g}")
    kts = c.find("Notes/KeyTracks")
    kts.clear()
    por_tecla: dict[int, list] = {}
    for pos, dur, key, vel in cfg.get("notas", []):
        t = pos_beats(pos) - ini
        if 0 <= t < largo:
            por_tecla.setdefault(int(key), []).append((t, float(dur), int(vel)))
    nid = 1
    for k_i, key in enumerate(sorted(por_tecla)):
        kt = ET.SubElement(kts, "KeyTrack", {"Id": str(k_i)})
        notes = ET.SubElement(kt, "Notes")
        for t, dur, vel in sorted(por_tecla[key]):
            ET.SubElement(notes, "MidiNoteEvent", {"Time": f"{t:g}", "Duration": f"{dur:g}", "Velocity": str(vel),
                                                   "OffVelocity": "64", "NoteId": str(nid)})
            nid += 1
        ET.SubElement(kt, "MidiKey", {"Value": str(key)})
    gen = c.find("Notes/NoteIdGenerator/NextId")
    if gen is not None:
        gen.set("Value", str(nid))
    for tag in ("Notes/PerNoteEventStore/EventLists", "Envelopes/Envelopes"):
        e = c.find(tag)
        if e is not None:
            e.clear()
    return c


def _agregar_localizadores(ls, locs: list[dict]) -> list[tuple[float, str]]:
    """Agrega localizadores al arrangement: [{"en": posición, "nombre": texto}]. Dos del spec en el mismo lugar se
    juntan en uno ("a · b"); si el proyecto ya tiene uno ahí, el del spec se saltea (los del productor no se tocan).
    Devuelve los salteados. Los ids de Locator son su propia cuenta (0, 1, 2...), no comparten NextPointeeId
    (verificado en .als de Live 12.1 y 12.3)."""
    afuera = ls.find("Locators")
    cont = afuera.find("Locators") if afuera is not None else None
    if cont is None:
        raise RuntimeError("El proyecto no tiene lista de locators (LiveSet/Locators/Locators)")
    por_tiempo: dict[float, list[str]] = {}
    for l in locs:
        por_tiempo.setdefault(pos_beats(l["en"]), []).append(str(l["nombre"]))
    viejos = cont.findall("Locator")
    ocupados = [float(_v(l, "Time")) for l in viejos]
    lid = max((int(l.get("Id")) for l in viejos), default=-1) + 1
    nuevos, salteados = [], []
    for t in sorted(por_tiempo):
        nombre = " · ".join(por_tiempo[t])
        if any(abs(t - o) < 1e-6 for o in ocupados):
            salteados.append((t, nombre))
            continue
        loc = ET.Element("Locator", {"Id": str(lid)})
        lid += 1
        for tag, val in (("LomId", "0"), ("Time", f"{t:g}"), ("Name", nombre), ("Annotation", ""),
                         ("IsSongStart", "false")):
            ET.SubElement(loc, tag, {"Value": val})
        nuevos.append(loc)
    # Misma indentación que Live (tabs): Locators/Locators/Locator/campos. Se sacan los hijos uno por uno porque
    # clear() también borraría el text/tail de la lista.
    todos = sorted(viejos + nuevos, key=lambda l: float(_v(l, "Time")))
    for ch in list(cont):
        cont.remove(ch)
    ind = afuera.text or "\n\t\t\t"
    cont.text = ind + "\t" if todos else None
    for i, loc in enumerate(todos):
        loc.text = ind + "\t\t"
        campos = list(loc)
        for j, c in enumerate(campos):
            c.tail = ind + ("\t\t" if j < len(campos) - 1 else "\t")
        loc.tail = ind + ("\t" if i < len(todos) - 1 else "")
        cont.append(loc)
    return salteados


def insertar(als: str | Path, spec: dict, base: Path | None = None) -> Path:
    als = Path(als)
    base = base or Path.cwd()
    root = ET.fromstring(gzip.open(als).read())
    ls = root.find("LiveSet")
    tracks = ls.find("Tracks")
    bpm = float(_v(ls, "MainTrack/DeviceChain/Mixer/Tempo/Manual"))
    siguiente = int(_v(ls, "NextPointeeId"))
    track_id = max(int(t.get("Id")) for t in tracks) + 1
    color = spec.get("color")
    pistas = spec.get("pistas", [])
    if not pistas and not spec.get("localizadores"):
        raise ValueError("El spec no tiene pistas ni localizadores")

    def plantilla_audio():
        # Mejor una pista suelta; en un proyecto con todo agrupado, cualquiera (la salida se pone aparte).
        cands = [t for t in tracks if t.tag == "AudioTrack"]
        for t in sorted(cands, key=lambda t: _v(t, "TrackGroupId") != "-1"):
            ev = t.find("DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events")
            if ev is not None and ev.find("AudioClip") is not None:
                return t, ev.find("AudioClip")
        raise RuntimeError("No encuentro una pista de audio con clips para usar de plantilla")

    nuevas = []
    if pistas:
        tpl_audio, tpl_clip = plantilla_audio()
        # Las pistas nuevas van sueltas, al Main: la salida se copia de una pista (o grupo) de arriba que vaya al Main.
        al_main = next((t for t in tracks if t.tag != "ReturnTrack" and _v(t, "TrackGroupId") == "-1"
                        and _v(t, "DeviceChain/AudioOutputRouting/Target") == "AudioOut/Main"), tpl_audio)
        salida_routing = copy.deepcopy(al_main.find("DeviceChain/AudioOutputRouting"))
        carpeta = als.parent / "Samples" / spec.get("carpeta_samples", "Nuevos (Claude)")
        carpeta.mkdir(parents=True, exist_ok=True)
    for p in pistas:
        if p["tipo"] == "audio":
            t = copy.deepcopy(tpl_audio)
            _limpiar_track(t, sacar_dispositivos=True)
            ev = t.find("DeviceChain/MainSequencer/Sample/ArrangerAutomation/Events")
            for i, cl in enumerate(sorted(p["clips"], key=lambda c: pos_beats(c["en"]))):
                if cl.get("archivo"):
                    src = Path(cl["archivo"])
                    if not src.is_absolute():
                        src = base / src
                    dst = carpeta / src.name
                    if not dst.exists() or os.path.getmtime(src) > os.path.getmtime(dst):
                        shutil.copy2(src, dst)
                else:
                    dst = _silencio(carpeta, bpm)
                rel = dst.relative_to(als.parent).as_posix()
                cfg = dict(cl, _bpm=bpm, _marcador=not cl.get("archivo"))
                cfg.setdefault("warp", p.get("warp", "beats"))
                ev.append(_clip_audio(tpl_clip, i, pos_beats(cl["en"]), dst, rel, _wav_info(dst), cfg, p.get("color", color)))
        elif p["tipo"] == "midi":
            def con_clip(t):
                ev = t.find("DeviceChain/MainSequencer/ClipTimeable/ArrangerAutomation/Events")
                return ev is not None and ev.find("MidiClip") is not None
            if p.get("plantilla"):
                cands = [t for t in tracks if t.tag == "MidiTrack" and _nombre(t) == p["plantilla"]]
            else:  # sin plantilla: cualquier pista MIDI con clips (se le sacan los dispositivos)
                cands = [t for t in tracks if t.tag == "MidiTrack" and con_clip(t)]
            if not cands:
                raise RuntimeError(f"No encuentro la pista MIDI {p.get('plantilla')!r}")
            src = cands[min(p.get("plantilla_indice", 0), len(cands) - 1)]
            ev_src = src.find("DeviceChain/MainSequencer/ClipTimeable/ArrangerAutomation/Events")
            tpl_mclip = ev_src.find("MidiClip")
            if tpl_mclip is None:
                raise RuntimeError(f"La pista {p['plantilla']!r} no tiene clips MIDI para usar de plantilla")
            tpl_mclip = copy.deepcopy(tpl_mclip)
            t = copy.deepcopy(src)
            _limpiar_track(t, sacar_dispositivos=bool(p.get("sin_dispositivos") or not p.get("plantilla")))
            ev = t.find("DeviceChain/MainSequencer/ClipTimeable/ArrangerAutomation/Events")
            for i, cl in enumerate(p["clips"]):
                ev.append(_clip_midi(tpl_mclip, i, cl, p.get("color", color)))
        else:
            raise ValueError(f"tipo de pista desconocido: {p['tipo']}")
        _nombrar(t, p["nombre"], p.get("color", color))
        _v(t, "TrackGroupId", -1)
        r = t.find("DeviceChain/AudioOutputRouting")
        r.clear()
        for ch in salida_routing:
            r.append(copy.deepcopy(ch))
        mixer = t.find("DeviceChain/Mixer")
        if "fader_db" in p:  # sin fader_db, un clon MIDI conserva el fader de su pista original
            _v(mixer, "Volume/Manual", f"{10 ** (p['fader_db'] / 20):.6f}")
        _v(mixer, "Speaker/Manual", "true")
        if p["tipo"] == "audio":
            _v(mixer, "Pan/Manual", 0)
            for th in mixer.iter("TrackSendHolder"):
                _v(th, "Send/Manual", "0.0003162277571")
        t.set("Id", str(track_id))
        track_id += 1
        siguiente = _renumerar(t, siguiente)
        nuevas.append(t)

    pos = next((i for i, t in enumerate(tracks) if t.tag == "ReturnTrack"), len(tracks))
    for k, t in enumerate(nuevas):
        tracks.insert(pos + k, t)
    _v(ls, "NextPointeeId", siguiente)
    for t, nombre in _agregar_localizadores(ls, spec.get("localizadores", [])):
        print(f"Aviso: ya hay un localizador en el compás {t / BPC + 1:g}; no agrego {nombre!r}")

    destino = als.parent / spec["salida"]
    if destino.resolve() == als.resolve():
        raise RuntimeError("La salida no puede ser el mismo proyecto")
    escribir_als(root, destino)
    return destino


def desde_archivo(als: str | Path, spec_path: str | Path) -> Path:
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    return insertar(als, spec, base=spec_path.parent)
