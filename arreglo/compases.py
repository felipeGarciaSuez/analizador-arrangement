"""Rasgos por beat y por compás + estados de los elementos (groove, bajo, tops, ganchos)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .espectro import Espectro, db
from .grilla import Grilla, envolvente_kick

NOMBRES_BANDAS = ["sub", "grave", "medio_grave", "medio", "medio_agudo", "agudo", "aire"]


@dataclass
class Compases:
    n: int
    t_inicio: np.ndarray
    banda_db: np.ndarray           # (7, n)
    total_db: np.ndarray           # (n,)
    ancho: np.ndarray              # (n,) 0 = mono, 0.5 = muy abierto
    ancho_banda: np.ndarray        # (7, n)
    centroide: np.ndarray          # (n,) Hz
    rolloff: np.ndarray            # (n,) Hz
    planitud: np.ndarray           # (n,)
    armonico_db: np.ndarray        # (n,) energía armónica 300 Hz–5 kHz (hooks, vocales, synths, pads)
    percusivo_db: np.ndarray       # (n,) energía percusiva total
    kick_frac: np.ndarray          # (n,) fracción de beats con kick con graves
    pulso_frac: np.ndarray         # (n,) fracción de beats con golpe en medios (kick con HP, clap)
    bajo_db: np.ndarray            # (n,) graves entre kicks (offbeat): proxy del bajo
    tops_db: np.ndarray            # (n,)
    slots_grave: np.ndarray        # (n, 16) fuerza de ataque en cada semicorchea (graves)
    slots_medio: np.ndarray        # (n, 16) (snare/clap/percusión 150 Hz–1,5 kHz)
    slots_agudo: np.ndarray        # (n, 16) (hats/shakers)
    onsets_medio: np.ndarray       # (n,) cantidad de ataques en medios (detecta redobles en fusas)
    beat_db: np.ndarray            # (n*4,) nivel total por beat
    beat_grave_db: np.ndarray      # (n*4,)
    beat_perc_db: np.ndarray       # (n*4,)
    beat_armonico_db: np.ndarray   # (n*4,)
    beat_feats: np.ndarray         # (n*4, N_LOG) espectro medio por beat (dB)
    beat_centroide: np.ndarray     # (n*4,)
    beat_agudo_db: np.ndarray      # (n*4,)
    beat_croma: np.ndarray         # (n*4, 12) croma normalizado por beat (identidad armónica/melódica)
    act_medio: np.ndarray          # (n,) semicorcheas con ataque claro en medios (relativo al compás)
    act8_medio: np.ndarray         # (n,) corcheas (posiciones pares) con ataque claro en medios
    tops_c8: np.ndarray            # (n,) contraste de ataques en corcheas offbeat (agudos) vs. el piso del compás
    tops_c16: np.ndarray           # (n,) ídem en semicorcheas impares
    tops_r16: np.ndarray           # (n,) semicorcheas / corcheas en agudos
    estados: dict = field(default_factory=dict)


def _pot_log(esp: Espectro, arr: np.ndarray, f_lo: float, f_hi: float) -> np.ndarray:
    idx = esp.idx_log(f_lo, f_hi)
    return arr[idx].sum(axis=0)


def _flujo_rel(a: np.ndarray, fps: float) -> np.ndarray:
    from scipy.ndimage import uniform_filter1d

    a = a.astype(np.float64)
    prev = np.maximum(np.concatenate([a[:1], a[:-1]]), np.concatenate([a[:2], a[:-2]]))
    ref = uniform_filter1d(a, size=max(3, int(0.5 * fps))) + 1e-6
    return np.maximum(a - prev, 0) / ref


def _norm_p98(x: np.ndarray) -> np.ndarray:
    ref = np.percentile(x, 98)
    return x / (ref + 1e-9)


def calcular(esp: Espectro, g: Grilla) -> Compases:
    from scipy.signal import find_peaks  # acá y no arriba: importar scipy.signal tarda ~2 s

    n = g.n_compases
    fps = esp.fps
    T = esp.n_frames
    t_ini = np.array([g.t_compas(k + 1) for k in range(n)])

    def fr(t):
        return int(np.clip(round(t * fps), 0, T - 1))

    low_pow = esp.banda_mid[0] + esp.banda_mid[1]
    low_db = db(low_pow)
    env_low = envolvente_kick(esp)
    # Ataques en medios y agudos: subida relativa de amplitud medida en el tiempo (resuelve fusas y hats,
    # y no depende de cuánto pad/voz haya sonando en la misma banda).
    env_mid = _flujo_rel(esp.medio_td, fps)
    env_hi = _flujo_rel(esp.agudo_td, fps)
    harm_mid = _pot_log(esp, esp.harm, 300, 5000)
    perc_all = esp.perc.sum(axis=0)
    hi_pow = esp.banda_mid[5] + esp.banda_mid[6]

    banda_db = np.zeros((7, n))
    ancho_banda = np.zeros((7, n))
    total_db, ancho, cen, rol, pla, arm, per, bajo, tops = (np.zeros(n) for _ in range(9))
    slots = {k: np.zeros((n, 16)) for k in ("grave", "medio", "agudo")}
    onsets_medio, act_medio, act8_medio, tops_c8, tops_c16, tops_r16 = (np.zeros(n) for _ in range(6))
    nb = n * 4
    beat_db, beat_grave, beat_perc, beat_arm, beat_cen, beat_hi = (np.zeros(nb) for _ in range(6))
    beat_feats = np.zeros((nb, esp.logspec.shape[0]))
    beat_croma = np.zeros((nb, 12))
    kick_lvl = np.zeros(nb)

    for k in range(n):
        a, b = fr(t_ini[k]), fr(t_ini[k] + g.compas)
        b = max(b, a + 1)
        bm = esp.banda_mid[:, a:b].mean(axis=1)
        bs = esp.banda_side[:, a:b].mean(axis=1)
        banda_db[:, k] = db(bm)
        ancho_banda[:, k] = bs / (bm + bs + 1e-12)
        total_db[k] = db(esp.total[a:b].mean())
        ancho[k] = bs[2:].sum() / (bm[2:].sum() + bs[2:].sum() + 1e-12)
        cen[k] = np.median(esp.centroide[a:b])
        rol[k] = np.median(esp.rolloff[a:b])
        pla[k] = np.median(esp.planitud[a:b])
        arm[k] = db(harm_mid[a:b].mean())
        per[k] = db(perc_all[a:b].mean())
        tops[k] = db(hi_pow[a:b].mean())
        for s in range(16):
            f = fr(t_ini[k] + s * g.beat / 4)
            slots["grave"][k, s] = env_low[max(0, f - 1):f + 3].max()
            slots["medio"][k, s] = env_mid[max(0, f - 1):f + 3].max()
            slots["agudo"][k, s] = env_hi[max(0, f - 1):f + 3].max()
        bajo_pows = []
        for q in range(4):
            j = k * 4 + q
            tb = t_ini[k] + q * g.beat
            fa, fb = fr(tb), max(fr(tb + g.beat), fr(tb) + 1)
            beat_db[j] = db(esp.total[fa:fb].mean())
            beat_grave[j] = db(low_pow[fa:fb].mean())
            beat_perc[j] = db(perc_all[fa:fb].mean())
            beat_arm[j] = db(harm_mid[fa:fb].mean())
            beat_cen[j] = np.median(esp.centroide[fa:fb])
            beat_hi[j] = db(hi_pow[fa:fb].mean())
            beat_feats[j] = esp.logspec[:, fa:fb].mean(axis=1)
            cr = esp.croma[:, fa:fb].mean(axis=1)
            beat_croma[j] = cr / (np.linalg.norm(cr) + 1e-12)
            kick_lvl[j] = low_db[fa:min(fa + 7, T)].max()
            oa, ob = fr(tb + 0.5 * g.beat), fr(tb + 0.95 * g.beat)
            bajo_pows.append(low_pow[oa:max(ob, oa + 1)].mean())
        bajo[k] = db(np.median(bajo_pows))  # mediana: un tom o un impacto aislado no es "bajo"
        # Regularidad de ataques DENTRO del compás (independiente del nivel absoluto): así un redoble
        # se ve aunque haya pads o voces fuertes en la misma banda.
        seg = env_mid[a:b]
        sm_k = slots["medio"][k]
        umbral_m = max(0.25, 0.4 * sm_k.max())
        act_medio[k] = int((sm_k >= umbral_m).sum())
        act8_medio[k] = int((sm_k[::2] >= umbral_m).sum())
        if len(seg) > 3:
            pk, _ = find_peaks(seg, height=max(0.2, 0.35 * seg.max()), distance=2)
            onsets_medio[k] = len(pk)
        piso_h = float(np.mean(env_hi[a:b])) + 0.02
        sa = slots["agudo"][k]
        tops_c8[k] = sa[[2, 6, 10, 14]].mean() / piso_h
        tops_c16[k] = sa[1::2].mean() / piso_h
        tops_r16[k] = sa[1::2].mean() / (sa[[2, 6, 10, 14]].mean() + 1e-6)

    for key in slots:
        slots[key] = _norm_p98(slots[key])

    # Kick: ataque fuerte en graves justo en el beat, claramente mayor que en las otras semicorcheas
    # (así un bajo en offbeat o rolling no se confunde con kick) + nivel de graves cercano al máximo.
    sg = slots["grave"]
    no_beat = np.median(sg[:, [s for s in range(16) if s % 4]], axis=1)
    golpe_grave = (sg[:, [0, 4, 8, 12]] > 0.2) & (sg[:, [0, 4, 8, 12]] > 1.3 * no_beat[:, None] + 0.05)
    lvl = kick_lvl.reshape(n, 4)
    ref_kick = np.percentile(lvl[golpe_grave], 90) if golpe_grave.any() else np.percentile(lvl, 95)
    kick_ok = golpe_grave & (lvl > ref_kick - 8)          # kick con sus graves completos
    kick_hp_ok = golpe_grave & (lvl <= ref_kick - 8)      # el golpe está, pero sin sub: kick con high-pass
    kick_frac = kick_ok.mean(axis=1)
    sm = slots["medio"]
    no_beat_m = np.median(sm[:, [s for s in range(16) if s % 4]], axis=1)
    pulso_medio = (sm[:, [0, 4, 8, 12]] > 0.15) & (sm[:, [0, 4, 8, 12]] > 1.5 * no_beat_m[:, None] + 0.03)
    pulso_frac = (pulso_medio | kick_hp_ok).mean(axis=1)

    c = Compases(
        n=n, t_inicio=t_ini, banda_db=banda_db, total_db=total_db, ancho=ancho, ancho_banda=ancho_banda,
        centroide=cen, rolloff=rol, planitud=pla, armonico_db=arm, percusivo_db=per,
        kick_frac=kick_frac, pulso_frac=pulso_frac, bajo_db=bajo, tops_db=tops,
        slots_grave=slots["grave"], slots_medio=slots["medio"], slots_agudo=slots["agudo"],
        onsets_medio=onsets_medio, beat_db=beat_db, beat_grave_db=beat_grave, beat_perc_db=beat_perc,
        beat_armonico_db=beat_arm, beat_feats=beat_feats, beat_centroide=beat_cen, beat_agudo_db=beat_hi,
        beat_croma=beat_croma, act_medio=act_medio, act8_medio=act8_medio, tops_c8=tops_c8, tops_c16=tops_c16, tops_r16=tops_r16,
    )
    c.estados = estados(c)
    return c


def _suavizar_estado(vals: list, min_len: int = 2) -> list:
    """Quita parpadeos de 1 compás (un fill no es una salida del bajo)."""
    out = list(vals)
    i = 0
    while i < len(out):
        j = i
        while j + 1 < len(out) and out[j + 1] == out[i]:
            j += 1
        if (j - i + 1) < min_len and 0 < i and j + 1 < len(out) and out[i - 1] == out[j + 1]:
            for q in range(i, j + 1):
                out[q] = out[i - 1]
        i = j + 1
    return out


def estados(c: Compases) -> dict:
    sonando = c.total_db > np.percentile(c.total_db, 95) - 40
    p90_bajo = np.percentile(c.bajo_db[sonando], 90) if sonando.any() else c.bajo_db.max()
    hay_bajo = c.bajo_db > p90_bajo - 10
    kick = c.kick_frac >= 0.75
    hp = (~kick) & (c.pulso_frac >= 0.75)
    groove = []
    for k in range(c.n):
        if not sonando[k]:
            groove.append("silencio")
        elif kick[k]:
            groove.append("kick+bajo" if hay_bajo[k] else "kick")
        elif hp[k]:
            groove.append("kick HP+bajo" if hay_bajo[k] else "kick HP")
        else:
            groove.append("bajo sin kick" if hay_bajo[k] else "sin beat")
    groove = _suavizar_estado(groove)

    p90_tops = np.percentile(c.tops_db[sonando], 90) if sonando.any() else c.tops_db.max()
    # Tops = ataques periódicos en agudos (corcheas offbeat o semicorcheas) que sobresalen del piso del compás.
    tops = (c.tops_db > p90_tops - 18) & (c.tops_c8 >= 3.0)
    tops16 = tops & (c.tops_c16 >= 3.0) & (c.tops_r16 >= 0.3)

    p90_arm = np.percentile(c.armonico_db[sonando], 90) if sonando.any() else c.armonico_db.max()
    ganchos = np.where(c.armonico_db > p90_arm - 6, "alto", np.where(c.armonico_db > p90_arm - 14, "medio", "bajo"))

    act_grave = (c.slots_grave > 0.3).sum(axis=1)
    redoble = np.where(c.onsets_medio >= 22, "fusas",
                       np.where(c.act_medio >= 12, "semicorcheas",
                                np.where(c.act8_medio >= 8, "corcheas", ""))).astype(object)
    # Dentro de un groove completo, kick + bajo en offbeat ya dan 8 ataques por compás: ahí solo es redoble
    # lo que sobresale claramente del patrón de los compases vecinos (un fill).
    for k in range(c.n):
        if groove[k] == "kick+bajo" and redoble[k]:
            vec = c.act_medio[max(0, k - 4):k + 5]
            ons = c.onsets_medio[max(0, k - 4):k + 5]
            if not (c.act_medio[k] >= np.median(vec) + 4 or c.onsets_medio[k] >= np.median(ons) + 8):
                redoble[k] = ""
    kick_roll = act_grave >= 7

    return {
        "groove": groove,
        "tops": [bool(v) for v in _suavizar_estado(list(tops))],
        "tops16": [bool(v) for v in _suavizar_estado(list(tops16))],
        "ganchos": _suavizar_estado(list(ganchos)),
        "redoble": list(redoble),
        "kick_roll": [bool(v) for v in kick_roll],
    }


def tiene_kick(groove: str) -> bool:
    return groove.startswith("kick") and "HP" not in groove


def tiene_bajo(groove: str) -> bool:
    return "bajo" in groove


def graves_llenos(groove: str) -> bool:
    return groove == "kick+bajo"
