"""Patrones de 16avos por compás desde los stems de una referencia: quién toca en cada 16avo.

Bandas: K = drums 30–150 Hz (kick), M = drums 300–3000 Hz (clap/snare/perc, incluye el click del kick),
H = drums 6–16 kHz (hats/ride/shaker), B = bass 30–300 Hz, O = other 200–8000 Hz (synths), V = vocals 200–8000 Hz.
Para cada 16avo guarda si hay ataque (subida de nivel en ~12 ms por encima del piso) y el nivel relativo al p98 de la
banda en todo el tema. Se guarda en referencias/<slug>/stems_analisis/patrones.json.

Límites: demucs deja pasar algo de bajo al stem de drums, así que K puede marcar golpes del bajo; M marca también el
ataque del kick. Para "quién habla cuándo" usá V y O (actividad) y B (ataques); para capas de batería, H y los niveles.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .audio import SR, cargar as cargar_audio

RAIZ = Path(__file__).resolve().parent.parent
NOM = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
HOP = 128
# (stem, lo, hi, umbral de ataque dB, piso dB bajo el p98)
BANDAS = {"K": ("drums", 30, 150, 6, 18), "M": ("drums", 300, 3000, 6, 20), "H": ("drums", 6000, 16000, 5, 22),
          "B": ("bass", 30, 300, 6, 18), "O": ("other", 200, 8000, 4, 20), "V": ("vocals", 200, 8000, 4, 22)}


def _env_db(x, lo, hi):
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, [lo, hi], btype="band", fs=SR, output="sos")
    y = sosfiltfilt(sos, x)
    e = np.sqrt(np.convolve(y ** 2, np.ones(HOP * 2) / (HOP * 2), mode="same")[::HOP] + 1e-12)
    return 20 * np.log10(e)


def _grilla(edb, t0, bar, umbral, piso):
    fr = SR / HOP
    step = bar / 16
    nov = np.concatenate([[0, 0], np.maximum(0, edb[2:] - edb[:-2])])
    n_bars = int((len(edb) / fr - t0) / bar)
    novs = np.zeros((n_bars, 16))
    lvl = np.full((n_bars, 16), -120.0)
    for b in range(n_bars):
        for s in range(16):
            t = t0 + b * bar + s * step
            i0, i1, j1 = int((t - 0.015) * fr), int((t + 0.035) * fr), int((t + step * 0.8) * fr)
            if i0 < 0 or j1 >= len(edb):
                continue
            novs[b, s] = nov[i0:i1].max()
            lvl[b, s] = edb[i0:j1].max()
    ref = np.percentile(lvl[lvl > -119], 98)
    rel = lvl - ref
    return ((novs > umbral) & (rel > -piso)), rel


def _nota_bajo(x, t):
    i0 = int(t * SR)
    seg = x[i0:i0 + int(0.09 * SR)]
    if len(seg) < 100:
        return ""
    X = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 16384))
    f = np.fft.rfftfreq(16384, 1 / SR)
    m = (f > 28) & (f < 260)
    k = int(round(12 * np.log2(f[m][np.argmax(X[m])] / 440) + 69))
    return NOM[k % 12] + str(k // 12 - 2)


def calcular(slug: str) -> dict:
    g = json.loads((RAIZ / "referencias" / slug / "analisis.json").read_text(encoding="utf-8"))["grilla"]
    bar, t0 = g["compas_s"], g["t_primer_compas"]
    st = RAIZ / "analisis" / slug / "stems"
    audio = {s: cargar_audio(st / f"{s}.wav").mean(0) for s in ("drums", "bass", "other", "vocals")}
    out = {"slug": slug, "bpm": g["bpm"], "compas_s": bar, "t0": t0, "bandas": {}}
    # Las 6 envolventes son independientes (filtrado + promedio sueltan el GIL): en paralelo, mismo resultado.
    with ThreadPoolExecutor(len(BANDAS)) as ex:
        envs = dict(zip(BANDAS, ex.map(lambda b: _env_db(audio[b[0]], b[1], b[2]), BANDAS.values())))
    for k, (stem, lo, hi, umbral, piso) in BANDAS.items():
        hits, rel = _grilla(envs[k], t0, bar, umbral, piso)
        out["bandas"][k] = {"hits": ["".join("x" if v else "." for v in fila) for fila in hits],
                            "nivel": [[round(float(v), 1) for v in fila] for fila in rel]}
    notas = []
    for b, fila in enumerate(out["bandas"]["B"]["hits"]):
        notas.append([_nota_bajo(audio["bass"], t0 + b * bar + i * bar / 16 + 0.01) if c == "x" else ""
                      for i, c in enumerate(fila)])
    out["notas_bajo"] = notas
    destino = RAIZ / "referencias" / slug / "stems_analisis" / "patrones.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(out), encoding="utf-8")
    return out


def cargar(slug: str) -> dict:
    p = RAIZ / "referencias" / slug / "stems_analisis" / "patrones.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return calcular(slug)


def celdas(pat: dict, banda: str, desde: int, compases: int, modo: str = "auto") -> str:
    """Cadena de 16avos para la grilla: 'x' ataque, '#' sonando fuerte, '-' sonando suave, '.' nada.

    modo 'ataques' (batería, bajo) o 'actividad' (synth, voz); 'auto' elige según la banda.
    """
    if modo == "auto":
        modo = "actividad" if banda in ("O", "V") else "ataques"
    piso = {"O": 14, "V": 16}.get(banda, 20)
    b = pat["bandas"][banda]
    s = []
    for k in range(desde - 1, desde - 1 + compases):
        if k < 0 or k >= len(b["hits"]):
            s.append("." * 16)
            continue
        if modo == "ataques":
            s.append(b["hits"][k])
        else:
            s.append("".join("#" if v > -piso else ("-" if v > -piso - 10 else ".") for v in b["nivel"][k]))
    return "".join(s)
