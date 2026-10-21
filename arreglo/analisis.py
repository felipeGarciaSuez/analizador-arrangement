"""Orquesta el análisis completo de un track y arma el diccionario (JSON) de resultados."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from . import audio, compases, diagnostico, eventos, espectro, grilla, secciones

ROL_POR_MACRO = {"intro": "intro", "bass_drop": "bass_drop", "outro": "outro"}
ROLES_VALIDOS = {"intro", "bass_drop", "break", "bridge", "basement", "build", "build_lento", "build_rapido",
                 "pipo", "drop", "outro"}


def _a_compas(token: str, g: grilla.Grilla) -> int:
    """Acepta '57' (compás) o '1:43' / '103.4s' (tiempo)."""
    token = token.strip()
    if ":" in token:
        mm, ss = token.split(":")
        t = int(mm) * 60 + float(ss)
        return int(round(g.compas_de(t)))
    if token.endswith("s"):
        return int(round(g.compas_de(float(token[:-1]))))
    return int(token)


def leer_secciones(path: str | Path, g: grilla.Grilla) -> list[tuple[int, str, str]]:
    """Archivo de secciones manual. Cada línea: `<compás|m:ss> <macro> [rol]`.
    Macros: intro, bass_drop, break_1, hd1, main_break, hd2, outro (o break_2, hd3...)."""
    filas = []
    for linea in Path(path).read_text(encoding="utf-8").splitlines():
        linea = linea.split("#", 1)[0].strip()
        if not linea:
            continue
        partes = re.split(r"[\s,;]+", linea)
        comp = _a_compas(partes[0], g)
        macro = partes[1] if len(partes) > 1 else "sin_nombre"
        if len(partes) > 2:
            rol = partes[2]
        elif macro in ROL_POR_MACRO:
            rol = ROL_POR_MACRO[macro]
        elif macro.startswith("hd"):
            rol = "drop"
        else:
            rol = "break"
        if rol not in ROLES_VALIDOS:
            raise ValueError(f"Rol desconocido '{rol}' en {path}. Válidos: {sorted(ROLES_VALIDOS)}")
        filas.append((comp, macro, rol))
    filas.sort()
    return filas


def _r(x, nd=1):
    return [round(float(v), nd) for v in x]


def analizar(path: str | Path, bpm: float | None = None, inicio: float | None = None,
             secciones_manual: str | Path | None = None, nombre: str | None = None,
             stems_dir: str | Path | None = None) -> dict:
    path = Path(path)
    x = audio.cargar(path)
    dur = x.shape[1] / audio.SR
    esp = espectro.calcular(x, audio.SR)
    del x
    g = grilla.detectar(esp, dur, bpm, inicio)
    c = compases.calcular(esp, g)
    # Recortar compases finales en silencio (colas de reverb, silencio del export).
    sonando = np.where(c.total_db > np.percentile(c.total_db, 95) - 45)[0]
    if len(sonando) and sonando[-1] < c.n - 1:
        g.n_compases = int(sonando[-1]) + 1
        c = compases.calcular(esp, g)
    ev = eventos.detectar(c)

    manual = leer_secciones(secciones_manual, g) if secciones_manual else None
    if manual:
        bordes = [comp - 1 for comp, _, _ in manual]
        segs = secciones.segmentar(c, ev, cortes_forzados=bordes)
        if manual[0][0] > 1:
            segs[0].rol, segs[0].macro = "intro", "intro"
        for s in segs:
            fila = next((f for f in manual if f[0] - 1 == s.inicio), None)
            if fila:
                s.macro, s.rol = fila[1], fila[2]
                s.es_pipo = fila[2] == "pipo"
        for s in segs:
            s.info["lleno"] = s.rol in ("drop", "bass_drop")
    else:
        segs = secciones.segmentar(c, ev)
        segs = secciones.etiquetar(segs, c, ev)
    ms = secciones.analizar_macros(c, segs, ev)
    rel = secciones.relaciones(c, ms)

    T = secciones.tension(c)
    res = {
        "version": 1,
        "nombre": nombre or path.stem,
        "archivo": str(path),
        "duracion_s": round(dur, 2),
        "grilla": {
            "bpm": round(g.bpm, 3), "beat_s": round(g.beat, 5), "compas_s": round(g.compas, 5),
            "t_primer_compas": round(g.t_primer_compas, 3), "n_compases": g.n_compases,
            "confianza_bpm": round(g.confianza_bpm, 1), "confianza_downbeat": round(g.confianza_downbeat, 2),
            "origen": g.origen,
        },
        "secciones_manual": bool(manual),
        "compases": {
            "groove": c.estados["groove"],
            "tops": c.estados["tops"],
            "tops16": c.estados["tops16"],
            "ganchos": c.estados["ganchos"],
            "redoble": c.estados["redoble"],
            "kick_roll": c.estados["kick_roll"],
            "energia_db": _r(c.total_db),
            "graves_db": _r(espectro.db(10 ** (c.banda_db[0] / 10) + 10 ** (c.banda_db[1] / 10))),
            "bajo_db": _r(c.bajo_db),
            "armonico_db": _r(c.armonico_db),
            "agudos_db": _r(c.tops_db),
            "ancho": _r(c.ancho, 3),
            "brillo_hz": _r(c.centroide, 0),
            "tension": _r(T, 2),
            "bandas_db": {nm: _r(c.banda_db[i]) for i, nm in enumerate(compases.NOMBRES_BANDAS)},
            "roles": _roles_por_compas(segs, c.n),
        },
        "segmentos": [{"inicio": s.inicio + 1, "fin": s.fin + 1, "rol": s.rol, "macro": s.macro,
                       "nombre": secciones.NOMBRE_ROL.get(s.rol, s.rol)} for s in segs],
        "secciones": ms,
        "eventos": ev,
        "relaciones": rel,
    }
    if stems_dir:
        from . import stems
        res["stems"] = stems.actividad(stems_dir, g)
    res["hallazgos"] = diagnostico.hallazgos(res)
    return res


def _roles_por_compas(segs, n) -> list[str]:
    out = [""] * n
    for s in segs:
        for k in range(s.inicio, min(n, s.fin + 1)):
            out[k] = s.rol
    return out


def guardar_json(res: dict, path: str | Path) -> None:
    import json

    def conv(o):
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(type(o))

    Path(path).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=conv), encoding="utf-8")


def cargar_json(path: str | Path) -> dict:
    import json

    return json.loads(Path(path).read_text(encoding="utf-8"))
