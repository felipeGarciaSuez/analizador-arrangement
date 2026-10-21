"""Línea de comandos del analizador de arrangement.

Uso (desde la carpeta del proyecto):
  arreglo analizar <audio> [--bpm 128] [--inicio 0.0] [--secciones archivo.txt] [--stems]
  arreglo comparar <mio> <referencia>     (cada uno: audio, analisis.json o carpeta de análisis)
  arreglo referencia <audio> --nombre "artista - tema" [--stems]   (guarda en referencias/; con --stems también
                                          analiza cada stem y los patrones de 16avos)
  arreglo als <proyecto.als>              (lee el arrangement real de Ableton)
  arreglo stems <audio>                   (separa drums/bass/vocals/other con demucs, si está instalado)
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "analisis"
REFS = RAIZ / "referencias"


def slug(s: str) -> str:
    s = re.sub(r"[^\w\-. ]+", "", s, flags=re.UNICODE).strip().replace(" ", "_")
    return s[:80] or "track"


def _consola_utf8():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _escribir(res: dict, carpeta: Path) -> None:
    from . import analisis, reporte

    carpeta.mkdir(parents=True, exist_ok=True)
    analisis.guardar_json(res, carpeta / "analisis.json")
    (carpeta / "reporte.md").write_text(reporte.markdown(res), encoding="utf-8")
    (carpeta / "reporte.html").write_text(reporte.html(res), encoding="utf-8")


def _resumen(res: dict) -> str:
    g = res["grilla"]
    lineas = [f"{res['nombre']}: {g['bpm']} BPM, {g['n_compases']} compases, compás 1 en {g['t_primer_compas']} s"]
    for m in res["secciones"]:
        partes = " + ".join(f"{p['nombre']}({p['compases']})" for p in m["partes"])
        lineas.append(f"  c.{m['inicio']:>4}–{m['fin']:<4} {m['nombre']:<20} {partes}")
    lineas.append(f"  hallazgos: {len(res.get('hallazgos', []))}")
    return "\n".join(lineas)


def _stems_para(audio: Path, nombre: str, forzar: bool = False) -> Path:
    from . import stems

    destino = SALIDA / slug(nombre) / "stems"
    if forzar or not stems.hay_stems(destino):
        print(f"Separando stems de {audio.name} (demucs, puede tardar varios minutos en CPU)...")
        stems.separar(audio, destino)
    return destino


def cmd_analizar(a) -> Path:
    from . import analisis

    audio = Path(a.audio)
    nombre = a.nombre or audio.stem
    stems_dir = _stems_para(audio, nombre) if a.stems else None
    t0 = time.time()
    res = analisis.analizar(audio, bpm=a.bpm, inicio=a.inicio, secciones_manual=a.secciones, nombre=nombre,
                            stems_dir=stems_dir)
    carpeta = Path(a.salida) if a.salida else SALIDA / slug(nombre)
    _escribir(res, carpeta)
    print(_resumen(res))
    print(f"\nListo en {time.time() - t0:.1f} s →\n  {carpeta / 'reporte.md'}\n  {carpeta / 'reporte.html'}\n  {carpeta / 'analisis.json'}")
    return carpeta


def _cargar_o_analizar(x: str, bpm, inicio, secciones, stems_flag) -> dict:
    from . import analisis

    p = Path(x)
    if p.is_dir() and (p / "analisis.json").exists():
        return analisis.cargar_json(p / "analisis.json")
    if p.suffix.lower() == ".json":
        return analisis.cargar_json(p)
    if not p.exists():
        for base in (REFS, SALIDA):
            cand = base / slug(x) / "analisis.json"
            if cand.exists():
                return analisis.cargar_json(cand)
        raise FileNotFoundError(f"No encuentro '{x}' (ni como archivo ni como análisis guardado).")
    stems_dir = _stems_para(p, p.stem) if stems_flag else None
    res = analisis.analizar(p, bpm=bpm, inicio=inicio, secciones_manual=secciones, stems_dir=stems_dir)
    _escribir(res, SALIDA / slug(res["nombre"]))
    return res


def cmd_comparar(a) -> Path:
    from . import analisis, diagnostico, reporte

    mio = _cargar_o_analizar(a.mio, a.bpm_mio, a.inicio_mio, a.secciones_mio, a.stems)
    ref = _cargar_o_analizar(a.referencia, a.bpm_ref, a.inicio_ref, a.secciones_ref, a.stems)
    comp = diagnostico.comparar(mio, ref)
    carpeta = Path(a.salida) if a.salida else SALIDA / "comparaciones" / f"{slug(mio['nombre'])}__vs__{slug(ref['nombre'])}"
    carpeta.mkdir(parents=True, exist_ok=True)
    analisis.guardar_json(comp, carpeta / "comparacion.json")
    (carpeta / "comparacion.md").write_text(reporte.markdown_comparacion(mio, ref, comp), encoding="utf-8")
    (carpeta / "comparacion.html").write_text(reporte.html(mio, ref, comp), encoding="utf-8")
    print("REFERENCIA → " + _resumen(ref))
    print("TU TRACK   → " + _resumen(mio))
    print(f"\nHallazgos de la comparación: {len(comp['hallazgos'])}")
    for h in comp["hallazgos"][:8]:
        print(f"  [P{h['prioridad']}] {h['seccion']}: {h['concepto']} — {h['detalle']}")
    print(f"\n→ {carpeta / 'comparacion.md'}\n→ {carpeta / 'comparacion.html'}")
    return carpeta


def _analizar_stems(res: dict, stems_dir: Path, carpeta: Path) -> None:
    """Cada stem con la grilla de la mezcla → <carpeta>/stems_analisis/<stem>/, y los patrones de 16avos.
    Da lo mismo que correr `analizar <stem>.wav --bpm X --inicio Y` uno por uno, sin pagar el arranque cuatro veces."""
    from . import analisis, patrones, stems

    g = res["grilla"]
    for s in stems.STEMS:
        t0 = time.time()
        r = analisis.analizar(stems_dir / f"{s}.wav", bpm=g["bpm"], inicio=g["t_primer_compas"],
                              nombre=f"{carpeta.name}_{s}")
        _escribir(r, carpeta / "stems_analisis" / s)
        print(f"  stem {s:<7} {r['grilla']['n_compases']} compases ({time.time() - t0:.1f} s)")
    patrones.calcular(carpeta.name)


def cmd_referencia(a) -> Path:
    from . import analisis

    p = Path(a.audio)
    nombre = a.nombre or p.stem
    stems_dir = None
    if p.suffix.lower() == ".json":
        res = analisis.cargar_json(p)
        res["nombre"] = nombre
    else:
        stems_dir = _stems_para(p, nombre) if a.stems else None
        res = analisis.analizar(p, bpm=a.bpm, inicio=a.inicio, secciones_manual=a.secciones, nombre=nombre,
                                stems_dir=stems_dir)
    carpeta = REFS / slug(nombre)
    _escribir(res, carpeta)
    print(_resumen(res))
    if stems_dir:
        print("\nAnalizando cada stem con la grilla de la mezcla...")
        _analizar_stems(res, stems_dir, carpeta)
        print(f"  → {carpeta / 'stems_analisis'} (un análisis por stem + patrones.json)")
    print(f"\nReferencia guardada en {carpeta}")
    return carpeta


def cmd_als(a) -> Path:
    from . import als, analisis

    p = Path(a.proyecto)
    res = als.leer(p)
    carpeta = Path(a.salida) if a.salida else SALIDA / slug(p.stem) / "als"
    carpeta.mkdir(parents=True, exist_ok=True)
    analisis.guardar_json(res, carpeta / "als.json")
    (carpeta / "als.md").write_text(als.markdown(res), encoding="utf-8")
    print(als.resumen(res))
    print(f"\n→ {carpeta / 'als.md'}\n→ {carpeta / 'als.json'}")
    return carpeta


def cmd_mapa(a) -> Path:
    from . import mapa

    spec = Path(a.propuesta)
    destino = Path(a.salida) if a.salida else spec.with_suffix(".html")
    destino.write_text(mapa.html(spec, documento_completo=True), encoding="utf-8")
    # Versión sin <html>/<head> para publicar como Artifact.
    destino.with_name(destino.stem + ".artifact.html").write_text(mapa.html(spec), encoding="utf-8")
    print(f"Mapa → {destino}")
    return destino


def cmd_insertar(a) -> Path:
    from . import als_insertar

    destino = als_insertar.desde_archivo(a.proyecto, a.spec)
    print(f"Proyecto con pistas nuevas → {destino}\n(el original no se modificó)")
    return destino


def cmd_stems(a) -> Path:
    p = Path(a.audio)
    d = _stems_para(p, a.nombre or p.stem, forzar=True)
    print(f"Stems en {d}")
    return d


def main(argv=None):
    _consola_utf8()
    ap = argparse.ArgumentParser(prog="arreglo", description="Analizador de arrangement (método ZERMELO).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analizar", help="Analiza un track (audio).")
    pa.add_argument("audio")
    pa.add_argument("--bpm", type=float)
    pa.add_argument("--inicio", type=float, help="segundo exacto del 1 del compás 1")
    pa.add_argument("--secciones", help="archivo con secciones manuales (ver README)")
    pa.add_argument("--nombre")
    pa.add_argument("--stems", action="store_true", help="separar y analizar stems (requiere demucs)")
    pa.add_argument("--salida")
    pa.set_defaults(f=cmd_analizar)

    pc = sub.add_parser("comparar", help="Compara tu track contra una referencia.")
    pc.add_argument("mio")
    pc.add_argument("referencia")
    for lado in ("mio", "ref"):
        pc.add_argument(f"--bpm-{lado}", type=float)
        pc.add_argument(f"--inicio-{lado}", type=float)
        pc.add_argument(f"--secciones-{lado}")
    pc.add_argument("--stems", action="store_true")
    pc.add_argument("--salida")
    pc.set_defaults(f=cmd_comparar)

    pr = sub.add_parser("referencia", help="Analiza y guarda un track de referencia en referencias/.")
    pr.add_argument("audio")
    pr.add_argument("--nombre")
    pr.add_argument("--bpm", type=float)
    pr.add_argument("--inicio", type=float)
    pr.add_argument("--secciones")
    pr.add_argument("--stems", action="store_true",
                    help="separar stems y analizar cada uno con la grilla de la mezcla + patrones (requiere demucs)")
    pr.set_defaults(f=cmd_referencia)

    pl = sub.add_parser("als", help="Lee un proyecto de Ableton Live (.als).")
    pl.add_argument("proyecto")
    pl.add_argument("--salida")
    pl.set_defaults(f=cmd_als)

    pm = sub.add_parser("mapa", help="Dibuja hoy vs propuesta (y referencias) desde un archivo de propuesta JSON.")
    pm.add_argument("propuesta")
    pm.add_argument("--salida")
    pm.set_defaults(f=cmd_mapa)

    pi = sub.add_parser("insertar", help="Escribe una copia del .als con pistas nuevas (sonidos propuestos).")
    pi.add_argument("proyecto")
    pi.add_argument("spec", help="JSON con las pistas y clips a agregar (ver arreglo/als_insertar.py)")
    pi.set_defaults(f=cmd_insertar)

    ps = sub.add_parser("stems", help="Separa stems con demucs.")
    ps.add_argument("audio")
    ps.add_argument("--nombre")
    ps.set_defaults(f=cmd_stems)

    args = ap.parse_args(argv)
    try:
        args.f(args)
    except (FileNotFoundError, RuntimeError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
