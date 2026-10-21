"""Reportes: Markdown (para Claude y para leer) con línea de tiempo compás a compás, y HTML visual."""
from __future__ import annotations

import json
from pathlib import Path

from .secciones import PUNK_FUERTE, PUNK_MEDIO

SIMB_ROL = {"intro": "I", "bass_drop": "b", "break": "K", "bridge": "r", "basement": "k", "build": "U",
            "build_lento": "u", "build_rapido": "U", "pipo": "P", "drop": "D", "outro": "O", "": "?"}
BLOQUES = " ▁▂▃▄▅▆▇█"
ANCHO_FILA = 64  # compases por bloque de la línea de tiempo


def _t(seg: float) -> str:
    seg = max(0.0, seg)
    return f"{int(seg // 60)}:{int(seg % 60):02d}"


def t_compas(a: dict, compas: float) -> float:
    g = a["grilla"]
    return g["t_primer_compas"] + (compas - 1) * g["compas_s"]


def _nivel(v: float, lo: float, hi: float) -> str:
    x = (v - lo) / (hi - lo + 1e-9)
    return BLOQUES[max(0, min(8, int(round(x * 8))))]


def _carriles(a: dict) -> list[tuple[str, list[str]]]:
    cp = a["compases"]
    n = a["grilla"]["n_compases"]
    e_max = max(cp["energia_db"])
    g_max = max(cp["graves_db"])
    t_max = max(cp["agudos_db"])
    kick = []
    for g in cp["groove"]:
        kick.append("█" if g in ("kick+bajo", "kick") else "▄" if "HP" in g else "·")
    bajo = ["█" if "bajo" in g else "·" for g in cp["groove"]]
    tops = ["█" if s else ("▄" if t else "·") for t, s in zip(cp["tops"], cp["tops16"])]
    gan = [{"alto": "█", "medio": "▄", "bajo": "·"}[v] for v in cp["ganchos"]]
    ev = [" "] * n
    pr = {"corte": 9, "redoble": 8, "kick_roll": 7, "riser": 6, "impacto": 5, "filtro_graves": 4,
          "groove": 3, "estereo": 2, "ganchos": 1, "tops16": 1, "tops": 1, "banda": 0}
    sim = {"corte": "x", "redoble": "R", "kick_roll": "K", "riser": "^", "impacto": "!", "filtro_graves": "~",
           "groove": "|", "estereo": "<", "ganchos": "+", "tops16": "+", "tops": "+", "banda": "+"}
    best = [-1] * n
    for e in a["eventos"]:
        rng = range(e["compas"], e.get("fin", e["compas"]) + 1) if e["tipo"] in ("redoble", "kick_roll", "riser") else [e["compas"]]
        for k in rng:
            i = k - 1
            if 0 <= i < n and pr[e["tipo"]] > best[i]:
                s = sim[e["tipo"]]
                if e["tipo"] == "banda" and e.get("valor", 0) < 0:
                    s = "-"
                if e["tipo"] in ("ganchos", "tops", "tops16") and ("baja" in e["detalle"] or "salen" in e["detalle"]):
                    s = "-"
                ev[i], best[i] = s, pr[e["tipo"]]
    punks = [" "] * n
    for m in a["secciones"]:
        for f in m["frases"]:
            for j, v in (f.get("punks_z") or {}).items():
                i = f["inicio"] - 1 + int(j) - 1
                if 0 <= i < n:
                    punks[i] = "█" if v >= PUNK_FUERTE else "▄" if v >= PUNK_MEDIO else "·"
    return [
        ("sección", [SIMB_ROL.get(r, "?") for r in cp["roles"]]),
        ("kick", kick), ("bajo", bajo), ("tops", tops), ("ganchos", gan),
        ("energía", [_nivel(v, e_max - 24, e_max) for v in cp["energia_db"]]),
        ("graves", [_nivel(v, g_max - 30, g_max) for v in cp["graves_db"]]),
        ("agudos", [_nivel(v, t_max - 24, t_max) for v in cp["agudos_db"]]),
        ("ancho", [_nivel(v, 0.0, 0.35) for v in cp["ancho"]]),
        ("tensión", [_nivel(v, -3, 4) for v in cp["tension"]]),
        ("eventos", ev),
        ("punks", punks),
    ]


def linea_de_tiempo(a: dict) -> str:
    n = a["grilla"]["n_compases"]
    carriles = _carriles(a)
    bloques = []
    for b0 in range(0, n, ANCHO_FILA):
        b1 = min(n, b0 + ANCHO_FILA)
        regla = ""
        tiempos = ""
        for g0 in range(b0, b1, 8):
            regla += f"{g0 + 1:<9}"
            tiempos += f"{_t(t_compas(a, g0 + 1)):<9}"
        lineas = [f"{'compás':<9}{regla.rstrip()}", f"{'tiempo':<9}{tiempos.rstrip()}"]
        for nom, vals in carriles:
            fila = ""
            for g0 in range(b0, b1, 8):
                fila += "".join(vals[g0:min(b1, g0 + 8)]) + " "
            lineas.append(f"{nom:<9}{fila.rstrip()}")
        bloques.append("\n".join(lineas))
    return "\n\n".join(bloques)


LEYENDA = """Leyenda (1 carácter = 1 compás, grupos de 8):
- sección: I intro · b bass drop · K break · r bridge · k break/basement · u build slow · U build / build fast · P PIPO · D hook drop · O outro
- kick: █ kick con graves · ▄ kick con high-pass · · sin kick   |   bajo: █ hay graves entre kicks (bajo) · · no
- tops: █ con semicorcheas · ▄ hats/shakers · · no   |   ganchos: capa armónica 300 Hz–5 kHz (hooks, vocal, synths, pads): █ alta · ▄ media · · baja
- energía / graves / agudos / ancho / tensión: ▁ bajo → █ alto (relativo al propio track)
- eventos: x corte (PIPO/edit) · R redoble · K kick roll · ^ riser/LP abriendo · ~ graves entrando/saliendo gradual · ! sub drop/impacto · | cambio de groove · + entra algo · - sale algo · < cambio estéreo
- punks (solo dentro de frases de 8): █ momento fuerte · ▄ momento medio · · nada destacable"""


def _tabla_secciones(a: dict) -> str:
    filas = ["| # | Sección | Compases | Tiempo | Largo | Partes internas | Energía rel. | Ganchos (dB) | 16avos | Ancho |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    e_max = max(m["promedio"]["total_db"] for m in a["secciones"])
    for i, m in enumerate(a["secciones"], 1):
        partes = ", ".join(f"{p['nombre']} {p['inicio']}–{p['fin']}" for p in m["partes"])
        pr = m["promedio"]
        filas.append(
            f"| {i} | **{m['nombre']}** | {m['inicio']}–{m['fin']} | {_t(t_compas(a, m['inicio']))} | {m['compases']} | "
            f"{partes} | {pr['total_db'] - e_max:+.1f} dB | {pr['armonico_db']:.1f} | {pr['tops16'] * 100:.0f}% | "
            f"{pr['ancho']:.2f} |")
    return "\n".join(filas)


def _punks_txt(f: dict) -> str:
    z = f.get("punks_z")
    if not z:
        return "—"
    out = []
    for j in range(1, 9):
        v = z.get(str(j))
        if v is None:
            out.append(" ")
        else:
            out.append("█" if v >= PUNK_FUERTE else "▄" if v >= PUNK_MEDIO else "·")
    return "`" + "".join(out) + "`"


def _detalle_secciones(a: dict) -> str:
    out = []
    for m in a["secciones"]:
        out.append(f"### {m['nombre']} — compases {m['inicio']}–{m['fin']} ({m['compases']}), "
                   f"{_t(t_compas(a, m['inicio']))}–{_t(t_compas(a, m['fin'] + 1))}")
        out.append("Partes: " + " → ".join(f"{p['nombre']} ({p['inicio']}–{p['fin']})" for p in m["partes"]))
        out.append("")
        out.append("| Frase | Parte | Punks P1…P8 | vs. frase anterior |")
        out.append("|---|---|---|---|")
        for f in m["frases"]:
            vs = f.get("vs_frase_anterior")
            if vs:
                txt = vs["lectura"]
                if vs["suma"]:
                    txt += " — suma: " + ", ".join(vs["suma"])
                if vs["saca"]:
                    txt += " — saca: " + ", ".join(vs["saca"])
            else:
                txt = "—"
            parte = f.get("parte", "")
            if "similitud_hook_con_frase_1" in f:
                parte += f" (hook {f['similitud_hook_con_frase_1']:.2f})"
            out.append(f"| {f['inicio']}–{f['fin']} | {parte} | {_punks_txt(f)} | {txt} |")
        b = m.get("build")
        if b:
            out.append("")
            out.append(f"**Build** (c. {b['compases_build'][0]}–{b['compases_build'][1]}, {b['largo_build']} compases):")
            out.append(f"- Rep: {'probable' if b['rep_probable'] else 'no detectado (el audio no lo muestra claro: preguntar)'}")
            out.append(f"- Roll: {'; '.join(b['roll']) if b['roll'] else 'no detectado'}")
            out.append(f"- Rise: {'; '.join(b['rise']) if b['rise'] else 'no detectado'}")
            out.append(f"- Grow: {'probable' if b['grow_probable'] else 'no detectado'} ({b['grow_detalle']})")
            out.append(f"- PIPO: {'; '.join(b['pipo_detalle']) if b['pipo'] else 'no detectado'}")
            out.append(f"- Compases con entradas/cambios (staging): {', '.join(map(str, b['staging_compases'])) or '—'}")
        out.append("")
    return "\n".join(out)


def _eventos_md(a: dict) -> str:
    filas = ["| Compás | Tiempo | Tipo | Qué pasa |", "|---|---|---|---|"]
    for e in a["eventos"]:
        comp = f"{e['compas']}" + (f".{e['beat']}" if e["beat"] != 1 else "")
        if e.get("fin") and e["fin"] != e["compas"]:
            comp += f"–{e['fin']}"
        filas.append(f"| {comp} | {_t(t_compas(a, e['compas'] + (e['beat'] - 1) / 4))} | {e['tipo']} | {e['detalle']} |")
    return "\n".join(filas)


def _relaciones_md(a: dict) -> str:
    rel = a.get("relaciones", {})
    out = []
    for cb in rel.get("contraste_breaks", []):
        txt = f"- **{cb['break']}** (contraste de graves {cb['contraste_db']} dB):"
        if "caida_graves_db" in cb:
            txt += f" desde {cb['drop_anterior']} los graves caen {cb['caida_graves_db']} dB (total {cb['caida_total_db']} dB);"
        if "retorno_graves_db" in cb:
            txt += f" al volver en {cb['drop_siguiente']} suben {cb['retorno_graves_db']} dB (total {cb['retorno_total_db']} dB)."
        out.append(txt)
    for p in rel.get("hook_drops", []):
        d = p["primera_frase"]
        out.append(f"- **{p['de']} → {p['a']}**: hook {p['lectura_hook']} (similitud {p['mismo_hook']}); "
                   f"largo {p['largo'][0]} → {p['largo'][1]} c.; 1ª frase: {d['lectura']}"
                   + (f" (suma: {', '.join(d['suma'])})" if d["suma"] else "")
                   + (f" (saca: {', '.join(d['saca'])})" if d["saca"] else "")
                   + ("; front-loading probable" if p.get("front_loading_probable") else ""))
    if "bass_drop_vs_hd1" in rel:
        b = rel["bass_drop_vs_hd1"]
        out.append(f"- **Bass drop vs HD1**: {b['lectura']} (capa armónica {b['capa_armonica_db']:+} dB, "
                   f"medio-grave {b['medio_grave_db']:+} dB, brillo {b['brillo_hz']:+} Hz en el HD1).")
    if "main_break_vs_break_1" in rel:
        r = rel["main_break_vs_break_1"]
        out.append(f"- **Main break vs break 1**: largo {r['largo'][0]} → {r['largo'][1]} c., ingredientes de build "
                   f"{r['ingredientes'][0]} → {r['ingredientes'][1]} → {'elevado' if r['elevado'] else 'NO elevado'}.")
    return "\n".join(out) or "—"


def _hallazgos_md(hs: list[dict]) -> str:
    if not hs:
        return "Sin hallazgos automáticos."
    out = []
    for i, h in enumerate(hs, 1):
        donde = h["seccion"] + (f", c. {h['compas']}" if h.get("compas") else "")
        out.append(f"{i}. **[P{h['prioridad']} · {h['nivel']}] {donde} — {h['concepto']}.** {h['detalle']} "
                   f"→ *{h['sugerencia']}*")
    return "\n".join(out)


def _stems_md(a: dict) -> str:
    st = a.get("stems")
    if not st:
        return ""
    n = a["grilla"]["n_compases"]
    lineas = []
    for nom, info in st["por_stem"].items():
        act = info["activo"]
        fila = ""
        for g0 in range(0, n, 8):
            fila += "".join("█" if v == 2 else "▄" if v == 1 else "·" for v in act[g0:g0 + 8]) + " "
        lineas.append(f"{nom:<9}{fila.rstrip()}")
    ev = "\n".join(f"- c. {e['compas']}: {e['detalle']}" for e in st["eventos"])
    return ("## Stems (separación de fuentes)\n\n```text\n" + "\n".join(lineas) + "\n```\n"
            "█ fuerte · ▄ suave · · ausente\n\n" + ev + "\n")


def markdown(a: dict) -> str:
    g = a["grilla"]
    dur = a["duracion_s"]
    partes = [
        f"# Análisis de arrangement — {a['nombre']}",
        "",
        f"- Archivo: `{a['archivo']}`",
        f"- **{g['bpm']} BPM** ({g['origen'].get('bpm')}) · compás = {g['compas_s']:.3f} s · "
        f"**{g['n_compases']} compases** · {_t(dur)}",
        f"- Compás 1 en {g['t_primer_compas']:.3f} s ({g['origen'].get('downbeat')}, confianza "
        f"{g['confianza_downbeat']}) · secciones {'manuales' if a.get('secciones_manual') else 'detectadas automáticamente'}",
        "",
        "> Verificá BPM y compás 1 contra tu DAW. Si no coinciden, re-analizá con `--bpm` / `--inicio`, "
        "o corregí las secciones con `--secciones archivo.txt`.",
        "",
        "## 1. Fórmula detectada",
        "",
        _tabla_secciones(a),
        "",
        "## 2. Línea de tiempo",
        "",
        "```text",
        linea_de_tiempo(a),
        "```",
        "",
        LEYENDA,
        "",
        _stems_md(a),
        "## 3. Relaciones entre secciones",
        "",
        _relaciones_md(a),
        "",
        "## 4. Hallazgos automáticos (punto de partida para el diagnóstico)",
        "",
        _hallazgos_md(a.get("hallazgos", [])),
        "",
        "## 5. Detalle por sección (frases de 8, punks, CLT, build)",
        "",
        _detalle_secciones(a),
        "## 6. Eventos compás a compás",
        "",
        _eventos_md(a),
        "",
        "## Límites del análisis por audio",
        "",
        "- Sin stems, \"ganchos\" es la energía armónica en medios: no distingue vocal de synth o pad.",
        "- Los punks miden cuánto se desvía cada compás del compás típico de su frase: detectan fills, edits y "
        "clusters, pero no dicen *qué* sonido es. Confirmar escuchando o con el `.als`.",
        "- Rep y grow son estimaciones indirectas. Reverb/delay se infieren por ancho estéreo y sostenido.",
    ]
    return "\n".join(partes) + "\n"


def markdown_comparacion(mio: dict, ref: dict, comp: dict) -> str:
    out = [
        f"# Comparación de arrangement — {mio['nombre']} vs. referencia {ref['nombre']}",
        "",
        f"- Tu track: {mio['grilla']['bpm']} BPM · {mio['grilla']['n_compases']} compases · {_t(mio['duracion_s'])}",
        f"- Referencia: {ref['grilla']['bpm']} BPM · {ref['grilla']['n_compases']} compases · {_t(ref['duracion_s'])}",
        "",
        "## 1. Secciones alineadas por función",
        "",
        "| Sección | Referencia (compases · largo · tiempo · energía) | Tu track | Diferencias |",
        "|---|---|---|---|",
    ]
    for f in comp["tabla"]:
        def cel(x):
            if not x:
                return "**— no está —**"
            return f"{x['compases']} · {x['largo']} c. · {x['tiempo']} · {x['energia_rel_db']:+.1f} dB"
        out.append(f"| **{f['seccion']}** | {cel(f['ref'])} | {cel(f['mio'])} | {'; '.join(f['diferencias']) or '—'} |")
    out += [
        "",
        "## 2. Hallazgos de la comparación (priorizados)",
        "",
        _hallazgos_md(comp["hallazgos"]),
        "",
        "## 3. Hallazgos propios de tu track (sin mirar la referencia)",
        "",
        _hallazgos_md(mio.get("hallazgos", [])),
        "",
        "## 4. Línea de tiempo — REFERENCIA",
        "",
        "```text",
        linea_de_tiempo(ref),
        "```",
        "",
        "## 5. Línea de tiempo — TU TRACK",
        "",
        "```text",
        linea_de_tiempo(mio),
        "```",
        "",
        LEYENDA,
        "",
        "## 6. Relaciones",
        "",
        "**Referencia**",
        "",
        _relaciones_md(ref),
        "",
        "**Tu track**",
        "",
        _relaciones_md(mio),
        "",
        "## 7. Detalle por sección — referencia",
        "",
        _detalle_secciones(ref),
        "## 8. Detalle por sección — tu track",
        "",
        _detalle_secciones(mio),
    ]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------
# HTML

def _datos_html(a: dict) -> dict:
    keep = {k: a[k] for k in ("nombre", "duracion_s", "grilla", "compases", "segmentos", "eventos", "hallazgos")}
    keep["secciones"] = [{k: m[k] for k in ("macro", "nombre", "inicio", "fin", "compases", "partes", "frases")}
                         for m in a["secciones"]]
    if a.get("stems"):
        keep["stems"] = a["stems"]
    return keep


def _alineacion(mio: dict, comp: dict) -> list[list[float]]:
    """Puntos (compás_mío, compás_ref) por sección alineada. Si a un track le falta una sección, la función
    salta ese tramo (dos puntos casi en el mismo x)."""
    pares = []
    for f in comp["tabla"]:
        if f["ref"] and f["mio"]:
            ri, rf = map(int, f["ref"]["compases"].split("–"))
            mi, mf = map(int, f["mio"]["compases"].split("–"))
            pares.append((mi, ri, mf + 1, rf + 1))
    pares.sort()
    nudos: list[list[float]] = []
    for mi, ri, mf, rf in pares:
        for x, y in ((mi, ri), (mf, rf)):
            if nudos and y <= nudos[-1][1]:
                continue
            if nudos and x <= nudos[-1][0]:
                nudos[-1][0] = x - 0.001  # salto: el tramo anterior termina justo antes
            nudos.append([float(x), float(y)])
    return nudos


def html(a: dict, ref: dict | None = None, comp: dict | None = None) -> str:
    data = {"tracks": [_datos_html(a)]}
    if ref is not None:
        data["tracks"] = [_datos_html(ref), _datos_html(a)]
        data["etiquetas"] = ["Referencia", "Tu track"]
        data["comparacion"] = comp
        data["alineacion"] = _alineacion(a, comp) if comp else []
    else:
        data["etiquetas"] = ["Track"]
    plantilla = (Path(__file__).parent / "plantilla.html").read_text(encoding="utf-8")
    titulo = a["nombre"] if ref is None else f"{a['nombre']} vs {ref['nombre']}"
    return (plantilla.replace("__TITULO__", titulo)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
