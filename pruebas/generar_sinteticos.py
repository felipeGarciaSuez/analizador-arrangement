"""Genera dos tracks sintéticos con arrangement CONOCIDO para probar el analizador:

- referencia_sintetica.wav (128 BPM, 156 compases): fórmula HD2 completa al estilo London's On Fire
  (intro, bass drop con lift, break 1 con HP + build + PIPO, HD1 con lift / B / punks, main break con 4 B,
  HD2 elevado con 16avos y front-loading, outro).
- mio_sintetico.wav (126 BPM, 88 compases): un track con fallas típicas (intro corta, sin bass drop,
  break sin contraste, build sin roll ni PIPO, drops sin lift ni punks, HD2 idéntico, outro corto).

Uso:  .venv\\Scripts\\python.exe pruebas\\generar_sinteticos.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sawtooth, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from arreglo.audio import guardar_wav  # noqa: E402

SR = 44100
RNG = np.random.default_rng(7)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def hp(x, f, order=4):
    return sosfilt(butter(order, f, "highpass", fs=SR, output="sos"), x)


def lp(x, f, order=4):
    return sosfilt(butter(order, f, "lowpass", fs=SR, output="sos"), x)


def tt(d):
    return np.arange(int(d * SR)) / SR


def kick(hpf=False):
    t = tt(0.32)
    f = 48 + 130 * np.exp(-t / 0.025)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.075)
    s += 0.25 * RNG.standard_normal(len(t)) * np.exp(-t / 0.002)
    if hpf:
        s = hp(s, 250) * 2.0
    return 0.9 * s


def hat(largo=0.05, decay=0.015, f=7500):
    t = tt(largo)
    return 0.22 * hp(RNG.standard_normal(len(t)), f) * np.exp(-t / decay)


def clap():
    t = tt(0.25)
    env = np.exp(-t / 0.08)
    for d in (0.0, 0.011, 0.022):
        env += 0.8 * np.exp(-np.maximum(t - d, 0) / 0.004) * (t >= d)
    return 0.45 * bp(RNG.standard_normal(len(t)), 900, 2600) * env


def snare(g=1.0):
    t = tt(0.12)
    s = bp(RNG.standard_normal(len(t)), 250, 1400) * np.exp(-t / 0.03) + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)
    return 0.4 * g * s


def tom(f0=120):
    t = tt(0.35)
    f = f0 * (0.75 + 0.25 * np.exp(-t / 0.05))
    return 0.6 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)


def perc():
    t = tt(0.09)
    return 0.3 * (np.sin(2 * np.pi * 820 * t) * np.exp(-t / 0.02) + 0.3 * bp(RNG.standard_normal(len(t)), 2000, 5000) * np.exp(-t / 0.01))


def crash(d=1.6):
    t = tt(d)
    return 0.25 * hp(RNG.standard_normal(len(t)), 3500) * np.exp(-t / 0.45)


def bass_note(f, dur, corte):
    t = tt(dur)
    s = sawtooth(2 * np.pi * f * t) + 0.6 * np.sin(2 * np.pi * f * t)
    env = np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.9))
    return 0.55 * lp(s, corte) * env


def stab(notas, dur, corte=3200):
    t = tt(dur)
    s = sum(sawtooth(2 * np.pi * f * t) for f in notas) / len(notas)
    return 0.35 * lp(s, corte) * np.minimum(1, t / 0.003) * np.exp(-t / (dur * 0.5))


def voz(f0, dur):
    t = tt(dur)
    vib = 1 + 0.01 * np.sin(2 * np.pi * 5.5 * t)
    s = sawtooth(2 * np.pi * np.cumsum(f0 * vib) / SR)
    s = bp(s, 600, 1000) + 0.7 * bp(s, 1100, 1700) + 0.3 * bp(s, 2400, 3200)
    return 0.6 * s * np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.03).clip(0)


def pad(notas, dur):
    t = tt(dur)
    L = sum(sawtooth(2 * np.pi * f * 1.003 * t) for f in notas)
    R = sum(sawtooth(2 * np.pi * f * 0.997 * t + 1.3) for f in notas)
    env = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.4).clip(0)
    return 0.12 * np.array([lp(L, 1800), lp(R, 1800)]) * env


def riser(dur, f0=400, f1=9000):
    n = int(dur * SR)
    out = np.zeros(n)
    blk = 2048
    noise = RNG.standard_normal(n)
    for i in range(0, n, blk):
        frac = i / n
        fc = f0 * (f1 / f0) ** frac
        seg = bp(noise[max(0, i - 512):i + blk], fc * 0.7, min(fc * 1.4, SR / 2 - 100))[-min(blk, n - i):]
        out[i:i + len(seg)] = seg * (0.05 + 0.5 * frac ** 1.5)
    return 0.6 * out


def subdrop():
    t = tt(1.6)
    f = 30 + 35 * np.exp(-t / 0.4)
    return 0.8 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.6)


class Track:
    def __init__(self, bpm, n_bars):
        self.bpm, self.n = bpm, n_bars
        self.beat = 60 / bpm
        self.bar = 4 * self.beat
        L = int((n_bars * self.bar + 3) * SR)
        self.buses = {k: np.zeros((2, L)) for k in ("seco", "verb")}

    def t(self, bar, beat=0.0):
        return ((bar - 1) * 4 + beat) * self.beat

    def add(self, sig, bar, beat=0.0, pan=0.0, bus="seco", gain=1.0):
        sig = np.asarray(sig, float)
        if sig.ndim == 1:
            sig = np.array([sig * (1 - max(0, pan)), sig * (1 + min(0, pan))])
        i = int(self.t(bar, beat) * SR)
        b = self.buses[bus]
        m = min(sig.shape[1], b.shape[1] - i)
        if m > 0:
            b[:, i:i + m] += gain * sig[:, :m]

    def render(self):
        ir_t = tt(1.8)
        irL = RNG.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.45)
        irR = RNG.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.45)
        irL /= np.sqrt(np.sum(irL ** 2))
        irR /= np.sqrt(np.sum(irR ** 2))
        v = self.buses["verb"]
        wet = np.array([fftconvolve(v[0], irL)[:v.shape[1]], fftconvolve(v[1], irR)[:v.shape[1]]]) * 0.45
        mix = self.buses["seco"] + v * 0.6 + wet
        return np.tanh(mix * 0.9)


ACORDE_A = [146.8, 174.6, 220.0]   # Dm
ACORDE_B = [130.8, 164.8, 196.0]   # C
ACORDE_HOOK2 = [233.1, 293.7, 349.2]


def beat_basico(tr, bars, kick_on=True, kick_hp=False, hats=True, clap_on=True, hats16=False, splash=True):
    for b in bars:
        for q in range(4):
            if kick_on:
                tr.add(kick(kick_hp), b, q)
            if hats:
                tr.add(hat(), b, q + 0.5, pan=0.2)
            if hats16:
                tr.add(hat(0.03, 0.008, 9000) * 0.6, b, q + 0.25, pan=-0.3)
                tr.add(hat(0.03, 0.008, 9000) * 0.6, b, q + 0.75, pan=-0.3)
            if clap_on and q in (1, 3):
                tr.add(clap(), b, q)
        if splash and ((b - 1) % 4) == 1:
            tr.add(hat(0.4, 0.15, 6000) * 1.2, b, 3.5, pan=-0.2)


def bajo(tr, bars, corte=380):
    for b in bars:
        for q in range(4):
            tr.add(bass_note(55 if (b % 2) else 65.4, tr.beat * 0.42, corte), b, q + 0.5)


def hook(tr, bars, variante="A"):
    for b in bars:
        pos = (b - 1) % 2
        if variante == "A":
            if pos == 0:
                tr.add(stab(ACORDE_A, tr.beat * 0.6), b, 0.25)       # sound 1 (entra demorado)
                tr.add(stab(ACORDE_A, tr.beat * 0.4), b, 1.75)
            else:
                st = stab(ACORDE_B, tr.beat * 0.5)                    # sound 2 con delay a la izquierda
                tr.add(st, b, 2.0)
                tr.add(st * 0.4, b, 2.75, pan=0.8)
        else:
            for q in (0.5, 1.5, 2.5, 3.5):
                tr.add(stab(ACORDE_HOOK2, tr.beat * 0.3, 1800 + 1200 * np.sin(q)), b, q, pan=-0.2 * np.cos(q))


def frase_vocal(tr, bar, seco=False, compases=2):
    notas = [293.7, 329.6, 349.2, 329.6, 293.7, 261.6, 293.7, 220.0]
    for i in range(compases * 4):
        if i % 4 == 3:
            continue
        tr.add(voz(notas[i % len(notas)], tr.beat * 0.85), bar, i, bus="seco" if seco else "verb")


def vox_rep(tr, bars):
    for b in bars:
        for q in (1.0, 3.0):
            tr.add(voz(392.0, tr.beat * 0.22) * 0.7, b, q, pan=0.3, bus="verb")


def punks_drop(tr, ini, fin, b_section=False):
    """P4 cluster y P8 cluster en cada frase de 8 del drop."""
    for f0 in range(ini, fin + 1, 8):
        p4, p8 = f0 + 3, f0 + 7
        if p4 <= fin:
            tr.add(snare(0.8), p4, 2.75)
            tr.add(snare(0.6), p4, 3.25)
            tr.add(tom(150), p4, 3.5)
            tr.add(hat(0.4, 0.15, 6000) * 1.4, p4, 3.75)
            if b_section:
                tr.add(tom(110), p4 + 1, 0)
        if p8 <= fin:
            tr.add(crash(0.8) * 0.8, p8, 2.0)
            tr.add(riser(tr.beat * 2, 2000, 12000) * 0.8, p8, 2.0)
            tr.add(tom(100), p8, 3.0)
            tr.add(tom(140), p8, 3.5)
            frase_vocal(tr, p8, seco=True, compases=1)


def generar_referencia(path: Path):
    tr = Track(128, 156)
    R = range
    # Intro 1–16
    beat_basico(tr, R(1, 17), clap_on=False)
    beat_basico(tr, R(9, 17), kick_on=False, hats=False, clap_on=True, splash=False)
    for b in (8, 16):
        tr.add(tom(130), b, 3.5)
    # Bass drop 17–32 (bajo cerrado) + lift en 25
    beat_basico(tr, R(17, 33))
    bajo(tr, R(17, 33), corte=300)
    vox_rep(tr, R(25, 33))
    for b in R(25, 33):
        tr.add(perc(), b, 1.75, pan=-0.5)
        tr.add(perc(), b, 3.25, pan=0.5)
    # Break 1: 33–48 (HP beat, bajo sigue, pad + espacio), vocal desde 41
    tr.add(crash(), 33, 0)
    tr.add(tom(110), 33, 0)
    beat_basico(tr, R(33, 55), kick_hp=True, clap_on=True)
    bajo(tr, R(33, 49), corte=250)
    for b in R(33, 55, 2):
        tr.add(pad(ACORDE_A if (b // 2) % 2 else ACORDE_B, tr.bar * 2), b, bus="verb")
    for b in R(41, 49, 2):
        frase_vocal(tr, b)
    # Build 49–54: rep, roll acelerando, riser
    for b in R(49, 55):
        rate = 2 if b < 51 else 4 if b < 53 else 8
        for i in range(4 * rate):
            tr.add(snare(1.5 + 1.5 * (b - 49) / 6), b, i / rate)
        for q in range(4):
            tr.add(voz(349.2, tr.beat * 0.3) * 0.6, b, q, bus="verb")
    tr.add(riser(tr.bar * 6), 49, 0, bus="verb")
    # PIPO 55–56: corte, vocal seco
    frase_vocal(tr, 55, seco=True)
    # HD1 57–80: A chill 57–64, A lift 65–72, B 73–80
    tr.add(crash(), 57, 0)
    beat_basico(tr, R(57, 81))
    bajo(tr, R(57, 81), corte=900)
    hook(tr, R(57, 73), "A")
    hook(tr, R(73, 81), "B")
    vox_rep(tr, R(65, 73))
    for b in R(65, 73):
        tr.add(perc(), b, 1.75, pan=-0.5)
        tr.add(perc(), b, 3.25, pan=0.5)
    punks_drop(tr, 57, 80, b_section=False)
    # Main break: bridge 81–84 (solo tops), basement 85–92 (pad + vocal + sub drop)
    beat_basico(tr, R(81, 85), kick_on=False, clap_on=False)
    for b in R(81, 93, 2):
        tr.add(pad(ACORDE_B if (b // 2) % 2 else ACORDE_A, tr.bar * 2), b, bus="verb")
    tr.add(subdrop(), 85, 0)
    for b in R(85, 93, 2):
        frase_vocal(tr, b)
    # Build slow 93–100 (vuelve beat con HP), build fast 101–106 (todos los rolls)
    beat_basico(tr, R(93, 107), kick_hp=True)
    for b in R(93, 107, 2):
        tr.add(pad(ACORDE_A, tr.bar * 2), b, bus="verb")
    for b in R(97, 107):
        rate = 4 if b < 103 else 8
        for i in range(4 * rate):
            tr.add(snare(1.5 + 1.5 * (b - 97) / 10), b, i / rate)
    beat_basico(tr, R(101, 107), kick_on=False, hats=False, clap_on=False, hats16=True, splash=False)
    tr.add(riser(tr.bar * 6, 300, 12000) * 1.2, 101, 0, bus="verb")
    for b in (105, 106):
        for i in range(8):
            tr.add(kick(True) * 0.8, b, i / 2)
    for b in R(97, 107):
        for q in range(4):
            tr.add(voz(392.0, tr.beat * 0.25) * 0.5, b, q, bus="verb")
    # PIPO 107–108
    frase_vocal(tr, 107, seco=True)
    # HD2 109–124: front-loading del vox rep + 16avos en tops
    tr.add(crash(), 109, 0)
    beat_basico(tr, R(109, 125), hats16=True)
    bajo(tr, R(109, 125), corte=900)
    hook(tr, R(109, 125), "A")
    vox_rep(tr, R(109, 125))
    punks_drop(tr, 109, 124)
    # Outro 125–156
    beat_basico(tr, R(125, 157), clap_on=True)
    bajo(tr, R(125, 141), corte=600)
    guardar_wav(path, tr.render())
    (path.with_suffix(".verdad.txt")).write_text(
        "1 intro\n17 bass_drop\n33 break_1 break\n49 break_1 build\n55 break_1 pipo\n57 hd1 drop\n"
        "81 main_break bridge\n85 main_break basement\n93 main_break build_lento\n101 main_break build_rapido\n"
        "107 main_break pipo\n109 hd2 drop\n125 outro\n", encoding="utf-8")


def generar_mio(path: Path):
    tr = Track(126, 88)
    R = range
    beat_basico(tr, R(1, 9), clap_on=False, splash=False)
    # Break 9–24 SIN contraste: el kick sigue completo
    beat_basico(tr, R(9, 33), splash=False)
    for b in R(9, 33, 2):
        tr.add(pad(ACORDE_A, tr.bar * 2), b, bus="verb")
    for b in R(17, 25, 2):
        frase_vocal(tr, b)
    # Build 25–32: solo un riser, sin roll, sin PIPO
    tr.add(riser(tr.bar * 8) * 0.7, 25, 0)
    # HD1 33–48: sin lift, sin punks
    beat_basico(tr, R(33, 49), splash=False)
    bajo(tr, R(33, 49), corte=900)
    hook(tr, R(33, 49), "A")
    # Break 49–56 (con HP) + build 57–64 con roll, sin PIPO
    beat_basico(tr, R(49, 65), kick_hp=True, splash=False)
    for b in R(49, 65, 2):
        tr.add(pad(ACORDE_B, tr.bar * 2), b, bus="verb")
    for b in R(49, 57, 2):
        frase_vocal(tr, b)
    for b in R(57, 65):
        for i in range(16):
            tr.add(snare(1.5 + 1.0 * (b - 57) / 8), b, i / 4)
    tr.add(riser(tr.bar * 8) * 0.8, 57, 0)
    # HD2 65–80 idéntico al HD1
    beat_basico(tr, R(65, 81), splash=False)
    bajo(tr, R(65, 81), corte=900)
    hook(tr, R(65, 81), "A")
    # Outro 81–88
    beat_basico(tr, R(81, 89), clap_on=False, splash=False)
    guardar_wav(path, tr.render())
    (path.with_suffix(".verdad.txt")).write_text(
        "1 intro\n9 break_1 break\n25 break_1 build\n33 hd1 drop\n49 main_break break\n57 main_break build\n"
        "65 hd2 drop\n81 outro\n", encoding="utf-8")


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "audio"
    out.mkdir(exist_ok=True)
    generar_referencia(out / "referencia_sintetica.wav")
    print("ok referencia_sintetica.wav")
    generar_mio(out / "mio_sintetico.wav")
    print("ok mio_sintetico.wav")
