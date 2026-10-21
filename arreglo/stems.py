"""Separación en stems (drums / bass / vocals / other) con demucs y actividad de cada stem por compás.

demucs es opcional. Instalación (una vez, ~1 GB con torch):
    uv pip install --python .venv\\Scripts\\python.exe demucs
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from . import audio

STEMS = {"drums": "batería", "bass": "bajo", "vocals": "voz", "other": "otros"}  # otros = synths, pads, FX


def hay_stems(d: Path) -> bool:
    return all((Path(d) / f"{s}.wav").exists() for s in STEMS)


def separar(path: Path, destino: Path, modelo: str = "htdemucs") -> Path:
    try:
        import demucs  # noqa: F401
    except ImportError as e:
        raise RuntimeError(
            "demucs no está instalado. Instalalo con:\n"
            "  uv pip install --python .venv\\Scripts\\python.exe demucs\n"
            "(o analizá sin --stems)."
        ) from e
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, "-m", "demucs.separate", "-n", modelo, "-o", tmp, str(path)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"demucs falló:\n{proc.stderr[-1500:]}")
        encontrados = list(Path(tmp).rglob("drums.wav"))
        if not encontrados:
            raise RuntimeError("demucs no generó los stems esperados.")
        carpeta = encontrados[0].parent
        for s in STEMS:
            shutil.move(str(carpeta / f"{s}.wav"), str(destino / f"{s}.wav"))
    return destino


def actividad(stems_dir: str | Path, g) -> dict:
    """Nivel por compás de cada stem → 2 fuerte / 1 suave / 0 ausente, y eventos de entrada/salida."""
    stems_dir = Path(stems_dir)
    n = g.n_compases
    sr = audio.SR
    niveles = {}
    for s, nombre in STEMS.items():
        p = stems_dir / f"{s}.wav"
        if not p.exists():
            continue
        mono = audio.cargar(p).mean(axis=0)
        lv = np.full(n, -120.0)
        for k in range(n):
            a = int(max(0, g.t_compas(k + 1)) * sr)
            b = int(max(0, g.t_compas(k + 2)) * sr)
            seg = mono[a:b]
            if len(seg):
                lv[k] = 10 * np.log10(np.mean(seg ** 2) + 1e-12)
        niveles[nombre] = lv
    if not niveles:
        raise RuntimeError(f"No hay stems en {stems_dir}")
    # Nivel de la mezcla por compás (suma de stems): un stem cuenta solo si se escucha DENTRO de la mezcla,
    # así el sangrado de la separación no aparece como "entra la voz".
    mezcla = 10 * np.log10(sum(10 ** (lv / 10) for lv in niveles.values()) + 1e-12)
    por_stem = {}
    eventos = []
    for nombre, lv in niveles.items():
        ref = np.percentile(lv, 95)
        if ref < -60:
            act = np.zeros(n, int)
        else:
            fuerte = (lv >= ref - 12) & (lv >= mezcla - 15)
            suave = (lv >= ref - 26) & (lv >= mezcla - 25)
            act = np.where(fuerte, 2, np.where(suave, 1, 0))
        # quitar parpadeos de un compás
        for k in range(1, n - 1):
            if act[k - 1] == act[k + 1] != act[k]:
                act[k] = act[k - 1]
        por_stem[nombre] = {"nivel_db": [round(float(v), 1) for v in lv], "activo": act.tolist()}
        for k in range(1, n):
            if act[k] != act[k - 1]:
                if act[k - 1] == 0:
                    txt = f"entra {nombre}"
                elif act[k] == 0:
                    txt = f"sale {nombre}"
                elif act[k] > act[k - 1]:
                    txt = f"sube {nombre}"
                else:
                    txt = f"baja {nombre}"
                eventos.append({"compas": k + 1, "stem": nombre, "detalle": txt})
    eventos.sort(key=lambda e: e["compas"])
    return {"carpeta": str(stems_dir), "por_stem": por_stem, "eventos": eventos}
