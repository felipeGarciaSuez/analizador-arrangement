"""Análisis espectral por frame: energía por banda (mid/side), espectro logarítmico, brillo y HPSS."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

# Los bloques de frames y las bandas son independientes y numpy/scipy sueltan el GIL: se reparten en hilos y el
# resultado es el mismo, número por número, que calculándolos en serie.
HILOS = max(1, min(8, os.cpu_count() or 1))

# Bandas con nombre musical. Los rangos están pensados para música electrónica.
BANDAS = [
    ("sub", 20, 60),            # sub del kick y del bajo
    ("grave", 60, 150),         # cuerpo del kick y fundamental del bajo
    ("medio_grave", 150, 400),  # armónicos del bajo, cuerpo de toms/claps, calor
    ("medio", 400, 1500),       # hooks, vocales, synths, stabs
    ("medio_agudo", 1500, 4000),  # presencia de vocales, ataque de claps/snares
    ("agudo", 4000, 10000),     # hats, shakers, brillo
    ("aire", 10000, 20000),     # aire, crashes, ruido de risers
]
N_LOG = 48
F_LOG_MIN, F_LOG_MAX = 30.0, 16000.0


@dataclass
class Espectro:
    sr: int
    hop: int
    n_fft: int
    n_frames: int
    banda_mid: np.ndarray    # (7, T) potencia
    banda_side: np.ndarray   # (7, T) potencia
    logspec: np.ndarray      # (N_LOG, T) dB del canal mid
    log_centros: np.ndarray  # (N_LOG,) Hz
    harm: np.ndarray         # (N_LOG, T) potencia armónica (HPSS)
    perc: np.ndarray         # (N_LOG, T) potencia percusiva (HPSS)
    centroide: np.ndarray    # (T,) Hz
    rolloff: np.ndarray      # (T,) Hz (85 %)
    planitud: np.ndarray     # (T,) 0..1 (1 = ruido)
    total: np.ndarray        # (T,) potencia total mid
    croma: np.ndarray        # (12, T) energía por clase de altura (100 Hz–5 kHz), para comparar hooks
    grave_td: np.ndarray     # (T,) amplitud de graves 30–150 Hz medida en el tiempo (ataques precisos del kick)
    medio_td: np.ndarray     # (T,) ídem 150 Hz–2 kHz (snares, claps, percusión, redobles)
    agudo_td: np.ndarray     # (T,) ídem 5–16 kHz (hats, shakers)

    @property
    def fps(self) -> float:
        return self.sr / self.hop

    def frame(self, t: float) -> int:
        return int(round(t * self.fps))

    def idx_log(self, f_lo: float, f_hi: float) -> np.ndarray:
        return np.where((self.log_centros >= f_lo) & (self.log_centros < f_hi))[0]


def _bordes_log(freqs: np.ndarray) -> np.ndarray:
    edges_hz = np.geomspace(F_LOG_MIN, F_LOG_MAX, N_LOG + 1)
    idx = np.searchsorted(freqs, edges_hz)
    for i in range(1, len(idx)):  # al menos un bin por banda
        if idx[i] <= idx[i - 1]:
            idx[i] = idx[i - 1] + 1
    return idx


def _env_td(mid: np.ndarray, sr: int, hop: int, n_frames: int, lo: float, hi: float) -> np.ndarray:
    """Envolvente de amplitud de una banda medida en el tiempo (5 ms): resuelve ataques rápidos
    (kicks, redobles en fusas, hats) que una STFT larga borronea."""
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfilt

    sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    y = sosfilt(sos, np.asarray(mid, np.float64))
    p = uniform_filter1d(np.multiply(y, y, out=y), size=max(1, int(0.005 * sr)))
    # máximo dentro de cada hop para no perder ataques entre muestras
    n = min(len(p) // hop, n_frames)
    env = np.zeros(n_frames)
    env[:n] = p[:n * hop].reshape(n, hop).max(axis=1)
    return np.sqrt(np.maximum(env, 0.0)).astype(np.float32)


def calcular(x: np.ndarray, sr: int, n_fft: int = 4096, hop: int = 512) -> Espectro:
    with ThreadPoolExecutor(HILOS) as ex:
        return _calcular(ex, x, sr, n_fft, hop)


def _calcular(ex: ThreadPoolExecutor, x: np.ndarray, sr: int, n_fft: int, hop: int) -> Espectro:
    from scipy.ndimage import median_filter

    mid = (x[0] + x[1]) * 0.5
    side = (x[0] - x[1]) * 0.5
    pad = n_fft // 2
    n_frames_td = 1 + len(mid) // hop
    mid64 = mid.astype(np.float64)
    envs = [ex.submit(_env_td, mid64, sr, hop, n_frames_td, lo, hi) for lo, hi in ((30, 150), (150, 2000), (5000, 16000))]
    mid = np.pad(mid, (pad, pad))
    side = np.pad(side, (pad, pad))
    n_frames = 1 + (len(mid) - n_fft) // hop
    win = np.hanning(n_fft).astype(np.float32)
    norm = 2.0 / float(np.sum(win)) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)

    band_idx = [(int(np.searchsorted(freqs, lo)), int(np.searchsorted(freqs, hi))) for _, lo, hi in BANDAS]
    log_idx = _bordes_log(freqs)
    log_centros = np.sqrt(freqs[log_idx[:-1]].clip(1) * freqs[np.minimum(log_idx[1:], len(freqs) - 1)])
    c_lo, c_hi = np.searchsorted(freqs, 100), np.searchsorted(freqs, 16000)
    r_lo, r_hi = np.searchsorted(freqs, 30), np.searchsorted(freqs, 20000)
    p_lo, p_hi = np.searchsorted(freqs, 200), np.searchsorted(freqs, 16000)
    k_lo, k_hi = np.searchsorted(freqs, 250), np.searchsorted(freqs, 5000)
    clase = (np.round(12 * np.log2(freqs[k_lo:k_hi] / 440.0)) + 9).astype(int) % 12  # 0 = C
    croma_map = np.zeros((k_hi - k_lo, 12), np.float32)
    croma_map[np.arange(k_hi - k_lo), clase] = 1.0

    banda_mid = np.zeros((len(BANDAS), n_frames), np.float32)
    banda_side = np.zeros((len(BANDAS), n_frames), np.float32)
    logpow = np.zeros((N_LOG, n_frames), np.float32)
    centroide = np.zeros(n_frames, np.float32)
    rolloff = np.zeros(n_frames, np.float32)
    planitud = np.zeros(n_frames, np.float32)
    total = np.zeros(n_frames, np.float32)
    croma = np.zeros((12, n_frames), np.float32)

    vm =sliding_window_view(mid, n_fft)[::hop]
    vs = sliding_window_view(side, n_fft)[::hop]
    chunk = 1024  # no cambiar: el producto de matrices del croma redondea distinto con otro tamaño de bloque

    def bloque(a: int) -> None:
        b = min(n_frames, a + chunk)
        pm = (np.abs(np.fft.rfft(vm[a:b] * win, axis=1)) ** 2 * norm).astype(np.float32)
        ps = (np.abs(np.fft.rfft(vs[a:b] * win, axis=1)) ** 2 * norm).astype(np.float32)
        csm = np.concatenate([np.zeros((b - a, 1), np.float32), np.cumsum(pm, axis=1)], axis=1)
        css = np.concatenate([np.zeros((b - a, 1), np.float32), np.cumsum(ps, axis=1)], axis=1)
        for k, (lo, hi) in enumerate(band_idx):
            banda_mid[k, a:b] = csm[:, hi] - csm[:, lo]
            banda_side[k, a:b] = css[:, hi] - css[:, lo]
        logpow[:, a:b] = (csm[:, log_idx[1:]] - csm[:, log_idx[:-1]]).T
        seg = pm[:, c_lo:c_hi]
        centroide[a:b] = (seg * freqs[c_lo:c_hi]).sum(1) / (seg.sum(1) + 1e-12)
        segr = csm[:, r_lo:r_hi] - csm[:, r_lo:r_lo + 1]
        tot_r = segr[:, -1:] + 1e-12
        rolloff[a:b] = freqs[r_lo + np.argmax(segr >= 0.85 * tot_r, axis=1)]
        segp = pm[:, p_lo:p_hi] + 1e-12
        planitud[a:b] = np.exp(np.mean(np.log(segp), axis=1)) / np.mean(segp, axis=1)
        total[a:b] = csm[:, -1]
        croma[:, a:b] = (np.sqrt(pm[:, k_lo:k_hi]) @ croma_map).T

    list(ex.map(bloque, range(0, n_frames, chunk)))
    grave_td, medio_td, agudo_td = (f.result() for f in envs)

    # El filtro (1, 31) trabaja fila por fila y el (9, 1) columna por columna: partirlos así da lo mismo.
    harm_med = np.empty_like(logpow)
    perc_med = np.empty_like(logpow)

    def filtrar_filas(r):
        harm_med[r] = median_filter(logpow[r], size=(1, 31), mode="nearest")

    def filtrar_columnas(c):
        perc_med[:, c] = median_filter(logpow[:, c], size=(9, 1), mode="nearest")

    filas = [slice(i[0], i[-1] + 1) for i in np.array_split(np.arange(N_LOG), HILOS) if len(i)]
    cols = [slice(i[0], i[-1] + 1) for i in np.array_split(np.arange(n_frames), HILOS) if len(i)]
    list(ex.map(filtrar_filas, filas))
    list(ex.map(filtrar_columnas, cols))
    h2, p2 = harm_med ** 2, perc_med ** 2
    mask_h = h2 / (h2 + p2 + 1e-20)
    harm = logpow * mask_h
    perc = logpow * (1.0 - mask_h)

    return Espectro(
        sr=sr, hop=hop, n_fft=n_fft, n_frames=n_frames,
        banda_mid=banda_mid, banda_side=banda_side,
        logspec=10 * np.log10(logpow + 1e-12), log_centros=log_centros,
        harm=harm, perc=perc,
        centroide=centroide, rolloff=rolloff, planitud=planitud, total=total, croma=croma,
        grave_td=_ajustar(grave_td, n_frames), medio_td=_ajustar(medio_td, n_frames),
        agudo_td=_ajustar(agudo_td, n_frames),
    )


def _ajustar(x: np.ndarray, n: int) -> np.ndarray:
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def db(p: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.asarray(p) + 1e-12)
