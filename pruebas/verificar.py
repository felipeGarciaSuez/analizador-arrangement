"""Prueba de punta a punta: lo que tiene que seguir andando después de cualquier cambio.

1. Genera los dos tracks sintéticos si faltan (pruebas/generar_sinteticos.py, siempre dan el mismo audio).
2. Los analiza y compara BPM y secciones contra la verdad conocida (también con un archivo de secciones manual).
3. Dibuja el mapa de ejemplo (ejemplos/mapa/propuesta.json).
4. Revisa que las skills de .claude/skills y .agents/skills sean iguales.

Uso:  .venv\\Scripts\\python.exe pruebas\\verificar.py
Sale con código 1 si algo falla (así lo usa GitHub Actions en cada PR).
"""
from __future__ import annotations

import filecmp
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
AUDIO = RAIZ / "pruebas" / "audio"

# Lo que el analizador tiene que encontrar en cada track sintético (nombre de la sección, compás inicial, final).
ESPERADO = {
    "referencia_sintetica.wav": (128.0, [("Intro", 1, 16), ("Bass drop", 17, 32), ("Break 1", 33, 56),
                                         ("Hook drop 1", 57, 80), ("Main break & build", 81, 108),
                                         ("Hook drop 2", 109, 124), ("Outro", 125, 156)]),
    "mio_sintetico.wav": (126.0, [("Intro", 1, 8), ("Break 1", 9, 32), ("Hook drop 1", 33, 48),
                                  ("Main break & build", 49, 64), ("Hook drop 2", 65, 80), ("Outro", 81, 88)]),
}
PIPOS_REFERENCIA = [55, 107]  # compás donde arranca cada PIPO de la referencia sintética

fallas: list[str] = []


def chequear(ok: bool, que: str, detalle: str = "") -> None:
    print(f"  {'OK  ' if ok else 'FALLA'} {que}" + (f" — {detalle}" if detalle and not ok else ""))
    if not ok:
        fallas.append(f"{que}: {detalle}")


def generar_si_faltan() -> None:
    if all((AUDIO / f).exists() for f in ESPERADO):
        return
    print("Generando los tracks sintéticos (~20 s)...")
    import importlib.util

    spec = importlib.util.spec_from_file_location("generar_sinteticos", RAIZ / "pruebas" / "generar_sinteticos.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    AUDIO.mkdir(exist_ok=True)
    gen.generar_referencia(AUDIO / "referencia_sintetica.wav")
    gen.generar_mio(AUDIO / "mio_sintetico.wav")


def secciones(res: dict) -> list[tuple[str, int, int]]:
    return [(m["nombre"], m["inicio"], m["fin"]) for m in res["secciones"]]


def probar_analisis() -> None:
    from arreglo import analisis

    for archivo, (bpm, esperado) in ESPERADO.items():
        print(f"\n{archivo}")
        t0 = time.time()
        res = analisis.analizar(AUDIO / archivo)
        chequear(res["grilla"]["bpm"] == bpm, f"BPM {bpm:g}", f"dio {res['grilla']['bpm']}")
        chequear(res["grilla"]["t_primer_compas"] < 0.05, "compás 1 al principio", f"dio {res['grilla']['t_primer_compas']} s")
        chequear(secciones(res) == esperado, "secciones", f"dio {secciones(res)}")
        if archivo == "referencia_sintetica.wav":
            pipos = [s["inicio"] for s in res["segmentos"] if s["rol"] == "pipo"]
            chequear(pipos == PIPOS_REFERENCIA, f"PIPO en {PIPOS_REFERENCIA}", f"dio {pipos}")
        print(f"  ({time.time() - t0:.1f} s)")

    print("\nreferencia_sintetica.wav con secciones manuales (ejemplos/secciones_londons_on_fire.txt)")
    res = analisis.analizar(AUDIO / "referencia_sintetica.wav",
                            secciones_manual=RAIZ / "ejemplos" / "secciones_londons_on_fire.txt")
    chequear(res["secciones_manual"] and secciones(res) == ESPERADO["referencia_sintetica.wav"][1],
             "secciones manuales", f"dio {secciones(res)}")


def probar_mapa() -> None:
    from arreglo import mapa

    print("\nMapa de ejemplo (ejemplos/mapa/propuesta.json)")
    try:
        html = mapa.html(RAIZ / "ejemplos" / "mapa" / "propuesta.json", documento_completo=True)
        chequear("Del 1 al 48" in html and len(html) > 20000, "se dibuja", "salió vacío o incompleto")
    except Exception as e:  # noqa: BLE001 — cualquier error del mapa es una falla de la prueba
        chequear(False, "se dibuja", repr(e))


def probar_skills() -> None:
    print("\nSkills (.claude/skills = .agents/skills)")
    a, b = RAIZ / ".claude" / "skills", RAIZ / ".agents" / "skills"
    distintos = []
    for skill in sorted(p.name for p in a.iterdir() if p.is_dir()):
        if not (b / skill / "SKILL.md").exists() or not filecmp.cmp(a / skill / "SKILL.md", b / skill / "SKILL.md", shallow=False):
            distintos.append(skill)
    sobran = sorted(p.name for p in b.iterdir() if p.is_dir() and not (a / p.name).exists())
    chequear(not distintos and not sobran, "iguales",
             f"distintas: {distintos}, sobran en .agents: {sobran}. Copiá .claude/skills a .agents/skills")


def main() -> None:
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8")
        except Exception:
            pass
    generar_si_faltan()
    probar_analisis()
    probar_mapa()
    probar_skills()
    print()
    if fallas:
        print(f"FALLARON {len(fallas)} chequeos:")
        for f in fallas:
            print(f"  - {f}")
        sys.exit(1)
    print("Todo OK.")


if __name__ == "__main__":
    main()
