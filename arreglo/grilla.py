"""Tempo, beats y compases: detecta BPM, fase del beat y el downbeat (el 1 de cada compás)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .espectro import Espectro, db


@dataclass
class Grilla:
    bpm: float
    beat: float                 # duración de un beat en segundos
    t_primer_compas: float      # tiempo del 1 del compás 1
    n_compases: int
    duracion: float
    confianza_bpm: float
    confianza_downbeat: float
    origen: dict = field(default_factory=dict)

    @property
    def compas(self) -> float:
        return self.beat * 4

    def t_compas(self, n: float) -> float:
        """Tiempo de inicio del compás n (1-indexado, admite fracciones)."""
        return self.t_primer_compas + (n - 1) * self.compas

    def compas_de(self, t: float) -> float:
        return 1 + (t - self.t_primer_compas) / self.compas

    def tiempos_beats(self) -> np.ndarray:
        n = self.n_compases * 4
        return self.t_primer_compas + np.arange(n + 1) * self.beat


def _envolvente(logspec: np.ndarray, fps: float) -> np.ndarray:
    from scipy.ndimage import uniform_filter1d

    d = np.diff(logspec, axis=1, prepend=logspec[:, :1])
    env = np.maximum(d, 0).mean(axis=0)
    env = env - uniform_filter1d(env, size=max(3, int(fps)))
    return np.maximum(env, 0)


def envolvente_kick(esp: Espectro) -> np.ndarray:
    """Subida ABSOLUTA de amplitud en graves (30–150 Hz): el kick se ve igual con o sin bajo sonando."""
    a = esp.grave_td.astype(np.float64)
    prev = np.maximum(np.concatenate([a[:1], a[:-1]]), np.concatenate([a[:2], a[:-2]]))
    return np.maximum(a - prev, 0)


def _estimar_bpm(env: np.ndarray, fps: float, lo=90.0, hi=180.0, centro=124.0) -> tuple[float, float]:
    x = env - env.mean()
    n = len(x)
    spec = np.fft.rfft(x, 2 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)[:n]
    ac /= ac[0] + 1e-12
    bpms = np.arange(lo, hi, 0.05)
    lags = 60.0 * fps / bpms
    grid = np.arange(n)
    score = np.interp(lags, grid, ac) + 0.5 * np.interp(2 * lags, grid, ac) + 0.25 * np.interp(4 * lags, grid, ac)
    prior = np.exp(-0.5 * (np.log2(bpms / centro) / 0.6) ** 2)
    s = score * prior
    i = int(np.argmax(s))
    conf = float((s[i] - np.median(s)) / (np.std(s) + 1e-12))
    return float(bpms[i]), conf


def _plegar(env: np.ndarray, period: float, nb: int = 64) -> np.ndarray:
    ph = (np.arange(len(env)) / period) % 1.0
    b = np.minimum((ph * nb).astype(int), nb - 1)
    return np.bincount(b, env, nb) / np.maximum(np.bincount(b, minlength=nb), 1)


def _afinar_bpm(env: np.ndarray, fps: float, bpm0: float, span=1.5, step=0.005) -> float:
    best, best_s = bpm0, -np.inf
    for bpm in np.arange(bpm0 - span, bpm0 + span + step, step):
        h = _plegar(env, 60.0 * fps / bpm)
        s = h.max() - np.median(h)
        if s > best_s:
            best, best_s = bpm, s
    return float(best)


def _fase(env: np.ndarray, period: float, nb: int = 64) -> float:
    """Fase (0..1 de beat) del pico del histograma plegado, con interpolación parabólica."""
    h = _plegar(env, period, nb)
    i = int(np.argmax(h))
    y0, y1, y2 = h[(i - 1) % nb], h[i], h[(i + 1) % nb]
    den = y0 - 2 * y1 + y2
    off = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
    return ((i + 0.5 + off) / nb) % 1.0


def detectar(esp: Espectro, duracion: float, bpm: float | None = None,
             t_downbeat: float | None = None) -> Grilla:
    fps = esp.fps
    env = _envolvente(esp.logspec, fps)
    env_k = envolvente_kick(esp)
    origen = {}

    if bpm is None:
        bpm0, conf = _estimar_bpm(env, fps)
        bpm = _afinar_bpm(env_k + 0.5 * env, fps, bpm0)
        r = round(bpm * 2) / 2
        if abs(bpm - r) < 0.04:
            bpm = r
        origen["bpm"] = "detectado"
    else:
        conf = 99.0
        origen["bpm"] = "indicado por el usuario"
    beat = 60.0 / bpm
    period = beat * fps

    if t_downbeat is not None:
        t0 = float(t_downbeat)
        conf_db = 99.0
        origen["downbeat"] = "indicado por el usuario"
    else:
        h_k = _plegar(env_k, period)
        use = env_k if (h_k.max() - np.median(h_k)) > 0.5 * (np.median(h_k) + 1e-9) else env
        fase = _fase(use, period)
        t_beat0 = (fase * period) / fps  # primer beat en [0, beat)
        # Para cada uno de los 4 desplazamientos posibles medimos cuánto cambia la música en el "1".
        beats = np.arange(t_beat0, duracion, beat)
        feats = []
        for tb in beats:
            a, b = esp.frame(tb), esp.frame(tb + beat)
            b = min(b, esp.n_frames)
            feats.append(esp.logspec[:, a:b].mean(axis=1) if b > a else np.zeros(esp.logspec.shape[0]))
        feats = np.array(feats)
        # Cambio entre los 2 compases que empiezan en el beat j y los 2 compases anteriores, salteando el beat
        # j-1: así un edit típico en el beat 4 (cortar el kick antes de la sección) no corre el "1" un beat.
        nov2 = np.zeros(len(beats))
        for j in range(9, len(beats) - 8):
            nov2[j] = np.linalg.norm(feats[j:j + 8].mean(0) - feats[j - 9:j - 1].mean(0))
        # ... y el cambio "seco" de 1 compás contra 1 compás (resuelve entradas con ataque lento, como pads).
        nov1 = np.zeros(len(beats))
        for j in range(4, len(beats) - 4):
            nov1[j] = np.linalg.norm(feats[j:j + 4].mean(0) - feats[j - 4:j].mean(0))

        def picos_norm(nov):
            # Solo cuentan los picos de cambio (máximos locales en ±2 beats), no la "rampa" alrededor.
            p = np.zeros_like(nov)
            for j in range(len(nov)):
                if nov[j] > 0 and nov[j] == nov[max(0, j - 2):j + 3].max():
                    p[j] = nov[j]
            return p / (p[p > 0].std() + 1e-9) if (p > 0).sum() > 2 else p

        # (No usamos "golpes fuertes": en house el clap cae en 2 y 4 y arrastraría el 1.)
        p1, p2 = picos_norm(nov1), picos_norm(nov2)
        scores = np.array([float(np.sum(p1[o::4] ** 2) + np.sum(p2[o::4] ** 2)) for o in range(4)])
        # Un export de DAW casi siempre arranca en el 1: leve preferencia por el desplazamiento cuyo primer
        # compás coincide con el primer sonido del track.
        tot = db(esp.total)
        sonido = np.where(tot > tot.max() - 40)[0]
        t_son = sonido[0] / fps if len(sonido) else 0.0
        for o in range(4):
            t_o = t_beat0 + o * beat
            dist = min(abs(((t_o - t_son) / beat + 2) % 4 - 2), 2.0)  # distancia en beats al primer sonido (mod compás)
            if dist < 0.25:
                scores[o] *= 1.3
        o = int(np.argmax(scores))
        conf_db = float(scores[o] / (np.mean(np.delete(scores, o)) + 1e-9))
        t0 = t_beat0 + o * beat
        origen["downbeat"] = "detectado"

    # Si el primer compás arranca muy tarde (hay un compás completo antes), retrocedemos.
    while t0 - 4 * beat > -0.5 * beat:
        t0 -= 4 * beat
    n_comp = int(np.floor((duracion - t0) / (4 * beat) + 0.5))
    return Grilla(bpm=float(bpm), beat=beat, t_primer_compas=float(t0), n_compases=max(1, n_comp),
                  duracion=duracion, confianza_bpm=float(conf), confianza_downbeat=conf_db, origen=origen)
