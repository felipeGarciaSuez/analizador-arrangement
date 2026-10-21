"""Segmentación en secciones, rol en la fórmula (intro, bass drop, break, build, PIPO, hook drop, outro),
frases de 8, punks (P1–P8), historias CLT, ingredientes del build y relaciones entre secciones."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .compases import Compases

CAT = {"kick+bajo": "lleno", "kick": "kick", "kick HP": "hp", "kick HP+bajo": "hp",
       "sin beat": "nada", "bajo sin kick": "nada", "silencio": "nada"}

PUNK_FUERTE, PUNK_MEDIO = 3.0, 1.5  # umbrales de z (sobre el cuerpo de la sección)
# Similitud de hook (croma centrado, 0–1). Calibrada con tracks de prueba: sin stems es una estimación.
SIM_MISMO, SIM_PARECIDO, SIM_B = 0.6, 0.45, 0.55

NOMBRE_ROL = {
    "intro": "Intro", "bass_drop": "Bass drop", "break": "Break", "bridge": "Bridge", "basement": "Break / basement",
    "build": "Build", "build_lento": "Build slow", "build_rapido": "Build fast", "pipo": "PIPO",
    "drop": "Hook drop", "outro": "Outro",
}


@dataclass
class Seg:
    inicio: int   # índice 0 del primer compás
    fin: int      # índice 0 del último compás (inclusive)
    rol: str = ""
    macro: str = ""
    es_pipo: bool = False
    info: dict = field(default_factory=dict)

    @property
    def largo(self) -> int:
        return self.fin - self.inicio + 1


# ---------------------------------------------------------------------------------------------
# Rasgos y novedad

def matriz_rasgos(c: Compases) -> np.ndarray:
    cols = [(c.banda_db[i], 1.5) for i in range(7)]
    cols += [(c.total_db, 1.5), (c.ancho, 0.02), (np.log2(c.centroide + 50), 0.1), (c.armonico_db, 1.5),
             (c.percusivo_db, 1.5), (c.kick_frac, 0.2), (c.bajo_db, 1.5), (c.tops_db, 1.5),
             (c.slots_agudo[:, 1::2].mean(1), 0.05), (c.onsets_medio, 2.0)]
    pesos = [1.3, 1.3, 1, 1, 1, 1, 1, 1, 0.8, 0.8, 1.2, 0.8, 1.5, 1.3, 1, 0.8, 0.8]
    F = []
    for (x, piso), w in zip(cols, pesos):
        F.append(w * (x - np.mean(x)) / max(np.std(x), piso))
    return np.array(F).T


def novedad(F: np.ndarray, L: int) -> np.ndarray:
    n, d = F.shape
    N = np.zeros(n)
    for b in range(1, n):
        a0, a1 = max(0, b - L), min(n, b + L)
        N[b] = np.linalg.norm(F[b:a1].mean(0) - F[a0:b].mean(0)) / np.sqrt(d)
    return N


def tension(c: Compases) -> np.ndarray:
    def z(x):
        return (x - np.median(x)) / (np.std(x) + 1e-9)
    red = np.array([{"": 0, "corcheas": 1, "semicorcheas": 2, "fusas": 3}[r] for r in c.estados["redoble"]])
    return z(np.log2(c.centroide + 50)) + z(c.tops_db) + z(c.onsets_medio) + 0.5 * z(c.total_db) + red


def _pendiente(y: np.ndarray) -> float:
    if len(y) < 2:
        return 0.0
    return float(np.polyfit(np.arange(len(y)), y, 1)[0])


# ---------------------------------------------------------------------------------------------
# Segmentación

def segmentar(c: Compases, eventos: list[dict], cortes_forzados: list[int] | None = None) -> list[Seg]:
    n = c.n
    if cortes_forzados:
        bordes = sorted({b for b in cortes_forzados if 0 < b < n})
        return _a_segs(bordes, n)

    F = matriz_rasgos(c)
    N4, N2 = novedad(F, 4), novedad(F, 2)
    med4, med2 = np.median(N4[1:]) + 1e-9, np.median(N2[1:]) + 1e-9
    cat = [CAT[gv] for gv in c.estados["groove"]]
    G = np.zeros(n)
    for b in range(1, n):
        if cat[b] != cat[b - 1] and (b + 1 >= n or cat[b + 1] == cat[b]):
            G[b] = 1
    # Entradas/salidas de elementos que persisten (las secciones se arman con eso).
    E = np.zeros(n)
    est = c.estados
    for e in eventos:  # saltos grandes en la zona de los hooks (400 Hz–4 kHz)
        if e["tipo"] == "banda" and ("medio " in e["detalle"] or "medio_agudo" in e["detalle"]) \
                and abs(e.get("valor", 0)) >= 4.5 and 0 < e["compas"] - 1 < n:
            E[e["compas"] - 1] += 1.0
    for clave, peso in (("ganchos", 1.5), ("tops", 1.0), ("tops16", 1.2)):
        v = est[clave]
        for b in range(2, n - 1):
            if v[b] != v[b - 1] and v[b] == v[b + 1] and v[b - 1] == v[b - 2]:
                E[b] += peso
    red = [r != "" for r in est["redoble"]]
    for b in range(1, n - 1):
        if red[b] and red[b + 1] and not red[b - 1]:
            E[b] += 0.8
    prior = np.array([0.5 if b % 8 == 0 else (0.25 if b % 4 == 0 else 0.0) for b in range(n)])
    S = N4 / med4 + 0.5 * N2 / med2 + 2.5 * G + E + prior
    S[0] = 0
    thr = max(2.6, float(np.percentile(S[1:], 80)))
    cand = [b for b in range(1, n) if S[b] >= thr and S[b] == S[max(1, b - 2):b + 3].max()]
    cand.sort(key=lambda b: S[b], reverse=True)
    bordes: list[int] = []
    for b in cand:
        dmin = 2 if G[b] else 4
        if all(abs(b - x) >= dmin for x in bordes) and b >= 2 and n - b >= 2:
            bordes.append(b)
    bordes.sort()
    segs = _a_segs(bordes, n)
    segs = _separar_pipos(segs, c, eventos)
    segs = _separar_builds(segs, c)
    return segs


def _a_segs(bordes: list[int], n: int) -> list[Seg]:
    pts = [0] + list(bordes) + [n]
    return [Seg(pts[i], pts[i + 1] - 1) for i in range(len(pts) - 1) if pts[i + 1] > pts[i]]


def _es_lleno(c: Compases, s: Seg) -> bool:
    cats = [CAT[c.estados["groove"][k]] for k in range(s.inicio, s.fin + 1)]
    return cats.count("lleno") / len(cats) >= 0.5


def _separar_pipos(segs: list[Seg], c: Compases, eventos: list[dict]) -> list[Seg]:
    cortes = [e for e in eventos if e["tipo"] == "corte" and e.get("valor", 0) >= 3]
    out: list[Seg] = []
    for i, s in enumerate(segs):
        sig = segs[i + 1] if i + 1 < len(segs) else None
        hecho = False
        if sig is not None and _es_lleno(c, sig) and not _es_lleno(c, s):
            for e in cortes:
                k = e["compas"] - 1
                if s.inicio < k <= s.fin and sig.inicio - k <= 2:
                    out.append(Seg(s.inicio, k - 1))
                    out.append(Seg(k, s.fin, es_pipo=True))
                    hecho = True
                    break
                if k == s.inicio and s.largo <= 2:
                    s.es_pipo = True
        if not hecho:
            out.append(s)
    return out


def _separar_builds(segs: list[Seg], c: Compases) -> list[Seg]:
    """Dentro de los tramos sin groove completo que desembocan en un drop (directo o vía otro build/PIPO),
    busca el compás donde arranca la subida sostenida de tensión y separa el build."""
    T = tension(c)
    segs = list(segs)
    i = len(segs) - 1
    cadena = False  # el segmento siguiente es drop, PIPO o build → este desemboca en un drop
    while i >= 0:
        s = segs[i]
        sig = segs[i + 1] if i + 1 < len(segs) else None
        if sig is None:
            cadena = False
        elif _es_lleno(c, sig) or sig.es_pipo:
            cadena = True
        if s.es_pipo or _es_lleno(c, s) or s.largo < 6 or not cadena:
            if _es_lleno(c, s):
                cadena = False
            i -= 1
            continue
        mejor, mejor_v = None, 0.0
        for cut in range(s.inicio + 2, s.fin - 2):
            antes, despues = T[s.inicio:cut], T[cut:s.fin + 1]
            sube = _pendiente(despues) * len(despues)
            v = sube - max(0.0, _pendiente(antes) * len(antes)) + (0.5 if (cut - s.inicio) % 4 == 0 else 0)
            if sube >= 2.0 and despues.mean() > antes.mean() + 0.5 and v > mejor_v:
                mejor, mejor_v = cut, v
        if mejor is not None:
            segs[i:i + 1] = [Seg(s.inicio, mejor - 1), Seg(mejor, s.fin)]
            cadena = False  # lo anterior al build ya es break
        else:
            cadena = _subida_simple(T, s) >= 2.0  # todo el segmento es build: seguir hacia atrás
        i -= 1
    return segs


def _subida_simple(T: np.ndarray, s: Seg) -> float:
    y = T[s.inicio:s.fin + 1]
    return _pendiente(y) * len(y) if len(y) >= 2 else 0.0


# ---------------------------------------------------------------------------------------------
# Etiquetado (rol en la fórmula)

def _subida(c: Compases, s: Seg, T: np.ndarray, eventos: list[dict]) -> float:
    y = T[s.inicio:s.fin + 1]
    sube = _pendiente(y) * len(y) if len(y) >= 2 else 0.0
    rango = set(range(s.inicio + 1, s.fin + 2))
    extra = 0.0
    for e in eventos:
        cubre = set(range(e["compas"], e.get("fin", e["compas"]) + 1)) & rango
        if e["tipo"] in ("redoble", "riser", "kick_roll") and cubre:
            extra += 1.5 + 1.0 * (len(cubre) / max(1, s.largo))
    return sube + extra


def etiquetar(segs: list[Seg], c: Compases, eventos: list[dict]) -> list[Seg]:
    T = tension(c)
    for s in segs:
        s.info["lleno"] = _es_lleno(c, s) and not s.es_pipo
        s.info["subida"] = round(_subida(c, s, T, eventos), 2)
        s.info["armonico_db"] = float(np.mean(c.armonico_db[s.inicio:s.fin + 1]))
        s.info["total_db"] = float(np.mean(c.total_db[s.inicio:s.fin + 1]))

    tipo = ["D" if s.info["lleno"] else "B" for s in segs]
    if "D" not in tipo:  # track sin groove completo: todo es break/build
        for s in segs:
            s.rol = "pipo" if s.es_pipo else ("build" if s.info["subida"] >= 2.5 else "break")
            s.macro = "break_1"
        return segs

    # Corridas consecutivas de D (drops) y de B (breaks).
    runs: list[tuple[str, list[int]]] = []
    for i, t in enumerate(tipo):
        if runs and runs[-1][0] == t:
            runs[-1][1].append(i)
        else:
            runs.append((t, [i]))

    # Intro: lo que hay antes del primer drop. Si antes del primer drop entran hooks/pads (capa armónica
    # claramente más alta que al principio) o hay un build/PIPO, ese tramo es un break previo, no intro.
    r0 = 0
    break_inicial: list[int] = []
    if runs[0][0] == "B":
        idx = runs[0][1]
        ref_arm = segs[idx[0]].info["armonico_db"]
        corte = len(idx)
        for j, i in enumerate(idx):
            if j == 0:
                continue
            s = segs[i]
            gch = c.estados["ganchos"][s.inicio:s.fin + 1]
            con_hooks = sum(g != "bajo" for g in gch) / len(gch) >= 0.6
            if s.es_pipo or (s.info["subida"] >= 2.5 and con_hooks) or \
                    (con_hooks and s.info["armonico_db"] >= ref_arm + 5):
                corte = j
                break
        for i in idx[:corte]:
            segs[i].rol, segs[i].macro = "intro", "intro"
        break_inicial = idx[corte:]
        r0 = 1

    # Outro: B al final (no los sigue ningún drop).
    r_fin = len(runs)
    if runs[-1][0] == "B" and len(runs) - 1 >= r0:
        for i in runs[-1][1]:
            segs[i].rol = "outro"
            segs[i].macro = "outro"
        r_fin = len(runs) - 1

    drops = [r for r in range(r0, r_fin) if runs[r][0] == "D"]
    breaks = [r for r in range(r0, r_fin) if runs[r][0] == "B"]

    # ¿El primer drop es un bass drop (presenta solo el groove)?
    bass_drop_r = None
    if len(drops) >= 2:
        primero = drops[0]
        arm_1 = np.mean([segs[i].info["armonico_db"] for i in runs[primero][1]])
        arm_resto = np.mean([segs[i].info["armonico_db"] for r in drops[1:] for i in runs[r][1]])
        hay_break_antes = bool(break_inicial) or any(b < primero for b in breaks)
        if len(drops) >= 3 or (arm_resto - arm_1 >= 2.5 and not hay_break_antes):
            bass_drop_r = primero

    n_hd = 0
    for r in drops:
        if r == bass_drop_r:
            for i in runs[r][1]:
                segs[i].rol, segs[i].macro = "bass_drop", "bass_drop"
        else:
            n_hd += 1
            for i in runs[r][1]:
                segs[i].rol, segs[i].macro = "drop", f"hd{n_hd}"

    # Outro dentro del último drop: cuando bajan claramente los ganchos.
    if drops:
        ult = runs[drops[-1]][1]
        if len(ult) >= 2 and drops[-1] != bass_drop_r:
            ref = segs[ult[0]].info["armonico_db"]
            corte = None
            for i in ult[1:]:
                if segs[i].inicio - segs[ult[0]].inicio >= 8 and segs[i].info["armonico_db"] <= ref - 4:
                    corte = i
                    break
            if corte is not None:
                for i in ult[ult.index(corte):]:
                    segs[i].rol, segs[i].macro = "outro", "outro"

    # Breaks: el primero es "break_1", el último antes del último drop es "main_break".
    grupos = ([break_inicial] if break_inicial else []) + [runs[r][1] for r in breaks]
    for nb_i, idx in enumerate(grupos):
        if len(grupos) >= 2 and nb_i == len(grupos) - 1:
            macro = "main_break"
        else:
            macro = f"break_{nb_i + 1}"
        for i in idx:
            segs[i].macro = macro
        _roles_break(segs, idx, macro, c)
    return segs


def _roles_break(segs: list[Seg], idx: list[int], macro: str, c: Compases | None = None) -> None:
    resto = []
    builds = []
    for i in idx:
        s = segs[i]
        if s.es_pipo:
            s.rol = "pipo"
        elif s.info["subida"] >= 2.5 and i != idx[0]:
            builds.append(i)
        else:
            resto.append(i)
    # Un build no puede quedar antes de un segmento sin subida (si no, era parte del break).
    while builds and resto and builds[0] < resto[-1]:
        resto.append(builds.pop(0))
        resto.sort()
    if not builds and len(resto) >= 2:
        builds.append(resto.pop())
    for i in builds:
        segs[i].rol = "build"
    if len(builds) >= 2:
        segs[builds[0]].rol = "build_lento"
        segs[builds[-1]].rol = "build_rapido"
    if len(resto) >= 2:
        # Basement = el tramo con menos batería (kick, pulso, tops); a igualdad, el de menos energía.
        def bateria(i):
            s = segs[i]
            if c is None:
                return 0.0
            sl = slice(s.inicio, s.fin + 1)
            return float(np.mean(c.kick_frac[sl]) + np.mean(c.pulso_frac[sl]) +
                         np.mean(np.array(c.estados["tops"][s.inicio:s.fin + 1], float)))
        clave = [(bateria(i), segs[i].info["total_db"]) for i in resto]
        imin = resto[min(range(len(resto)), key=lambda j: clave[j])]
        for i in resto:
            segs[i].rol = "basement" if i == imin else "break"
        if resto[0] != imin and (bateria(resto[0]) > bateria(imin) + 0.3 or
                                 segs[resto[0]].info["total_db"] > segs[imin].info["total_db"] + 2):
            segs[resto[0]].rol = "bridge"
    else:
        for i in resto:
            segs[i].rol = "break"


# ---------------------------------------------------------------------------------------------
# Macros (secciones de la fórmula) y su análisis interno

ORDEN_NOMBRES = {"intro": "Intro", "bass_drop": "Bass drop", "outro": "Outro", "main_break": "Main break & build"}


def nombre_macro(m: str) -> str:
    if m in ORDEN_NOMBRES:
        return ORDEN_NOMBRES[m]
    if m.startswith("hd"):
        return f"Hook drop {m[2:]}"
    if m.startswith("break_"):
        return f"Break {m[6:]}"
    return m


def macros(segs: list[Seg]) -> list[dict]:
    out = []
    for s in segs:
        if out and out[-1]["macro"] == s.macro:
            out[-1]["fin"] = s.fin
            out[-1]["segs"].append(s)
        else:
            out.append({"macro": s.macro, "inicio": s.inicio, "fin": s.fin, "segs": [s]})
    return out


def _feats_con_piso(c: Compases) -> np.ndarray:
    """Espectro por beat con piso por banda (35 dB bajo su p95) para que el 'casi silencio' no meta ruido."""
    if not hasattr(c, "_feats_piso"):
        ref = np.percentile(c.beat_feats, 95, axis=0)
        c._feats_piso = np.maximum(c.beat_feats, ref - 35)
    return c._feats_piso


def punks_frase(c: Compases, ini: int, fin: int) -> np.ndarray:
    """Fuerza de 'momento' de cada compás de una frase: cuánto AGREGA (fill, cluster, crash, vocal) o SACA
    (edit, HP, stop) respecto del cuerpo de la frase. Se mide beat a beat y se toma el beat más marcado."""
    F = _feats_con_piso(c)
    bars = list(range(ini, fin + 1))
    M = np.array([F[k * 4:(k + 1) * 4] for k in bars])  # (b, 4, NB)
    nb = len(bars)
    # ¿El hook alterna cada 2 compases (sound 1 / sound 2)? Entonces cada compás se compara con los de su
    # misma paridad; si no, con todos. Se mira el "cuerpo" (beats 1–2) para no confundirlo con los punks.
    cuerpo = M[:, :2]
    d1 = np.mean([np.abs(cuerpo[i] - cuerpo[i + 1]).mean() for i in range(nb - 1)]) if nb > 1 else 0
    d2 = np.mean([np.abs(cuerpo[i] - cuerpo[i + 2]).mean() for i in range(nb - 2)]) if nb > 2 else d1
    p25 = np.zeros_like(M)
    if nb >= 6 and d2 < 0.7 * d1:
        for par in (0, 1):
            idx = list(range(par, nb, 2))
            p25[idx] = np.percentile(M[idx], 25, axis=0)
    else:
        p25[:] = np.percentile(M, 25, axis=0)
    p50 = np.median(M, axis=0)
    agrega = np.maximum(M - p25, 0).mean(axis=2)   # (b, 4) lo que el compás suma sobre el cuerpo
    saca = np.maximum(p50 - M - 3.0, 0).mean(axis=2)  # lo que saca (HP, stop, edit), con margen de 3 dB
    por_beat = agrega + 0.7 * saca
    sl = c.slots_medio[bars][:, 8:16].sum(1) + c.slots_agudo[bars][:, 8:16].sum(1)
    tr = np.maximum(sl - np.median(sl), 0)
    return por_beat.max(axis=1) + 0.5 * tr


def _media(c: Compases, a: int, b: int) -> dict:
    sl = slice(a, b + 1)
    return {
        "bandas_db": {nm: float(np.mean(c.banda_db[i, sl])) for i, nm in
                      enumerate(["sub", "grave", "medio_grave", "medio", "medio_agudo", "agudo", "aire"])},
        "total_db": float(np.mean(c.total_db[sl])),
        "armonico_db": float(np.mean(c.armonico_db[sl])),
        "ancho": float(np.mean(c.ancho[sl])),
        "brillo_hz": float(np.median(c.centroide[sl])),
        "tops16": float(np.mean(np.array(c.estados["tops16"][a:b + 1], float))),
        "tops": float(np.mean(np.array(c.estados["tops"][a:b + 1], float))),
        "onsets_medio": float(np.mean(c.onsets_medio[sl])),
    }


def comparar_bloques(m1: dict, m2: dict) -> dict:
    """Diferencias de m2 respecto de m1 (lift si m2 suma algo, anti-lift si saca)."""
    d_b = {k: round(m2["bandas_db"][k] - m1["bandas_db"][k], 1) for k in m1["bandas_db"]}
    d = {
        "bandas_db": d_b,
        "armonico_db": round(m2["armonico_db"] - m1["armonico_db"], 1),
        "ancho": round(m2["ancho"] - m1["ancho"], 3),
        "tops16": round(m2["tops16"] - m1["tops16"], 2),
        "onsets_medio": round(m2["onsets_medio"] - m1["onsets_medio"], 1),
    }
    suma, saca = [], []
    for k in ("medio", "medio_agudo", "agudo", "aire"):
        if d_b[k] >= 1.5:
            suma.append(f"+{d_b[k]} dB en {k}")
        elif d_b[k] <= -1.5:
            saca.append(f"{d_b[k]} dB en {k}")
    for k in ("sub", "grave", "medio_grave"):
        if d_b[k] >= 2.0:
            suma.append(f"+{d_b[k]} dB en {k}")
        elif d_b[k] <= -2.0:
            saca.append(f"{d_b[k]} dB en {k}")
    if d["tops16"] >= 0.5:
        suma.append("entran semicorcheas en tops")
    elif d["tops16"] <= -0.5:
        saca.append("salen semicorcheas de tops")
    if d["armonico_db"] >= 2.0:
        suma.append(f"capa armónica +{d['armonico_db']} dB")
    elif d["armonico_db"] <= -2.0:
        saca.append(f"capa armónica {d['armonico_db']} dB")
    if d["ancho"] >= 0.03:
        suma.append("más ancho estéreo")
    elif d["ancho"] <= -0.03:
        saca.append("menos ancho estéreo")
    if m1["onsets_medio"] > 0 and d["onsets_medio"] >= max(2, 0.25 * m1["onsets_medio"]):
        suma.append("más ataques en medios (percusión/edits)")
    d["suma"], d["saca"] = suma, saca
    d["lectura"] = ("lift" if suma and not saca else "anti-lift" if saca and not suma
                    else "cambio (suma y saca)" if suma and saca else "igual (sin lift)")
    return d


def similitud_croma(c: Compases, a1: int, a2: int, largo: int) -> float:
    """Parecido (0–1) entre dos tramos, beat a beat, del contenido armónico/melódico: ¿es el mismo hook?"""
    largo = max(1, min(largo, c.n - a1, c.n - a2))
    x = c.beat_croma[a1 * 4:(a1 + largo) * 4]
    y = c.beat_croma[a2 * 4:(a2 + largo) * 4]
    m = min(len(x), len(y))
    if m == 0:
        return 0.0
    x, y = x[:m], y[:m]
    mu = np.vstack([x, y]).mean(axis=0)  # lo común (tonalidad, pads) se resta: queda el patrón del hook
    xc, yc = x - mu, y - mu
    num = np.sum(xc * yc, axis=1)
    den = np.linalg.norm(xc, axis=1) * np.linalg.norm(yc, axis=1) + 1e-9
    return float(np.clip(np.mean(num / den), 0, 1))


def analizar_macros(c: Compases, segs: list[Seg], eventos: list[dict]) -> list[dict]:
    ms = macros(segs)
    # Punks: fuerza cruda por compás y escala por sección (los momentos son relativos al cuerpo de cada
    # sección), con un piso para que una sección estática no "invente" momentos con ruido.
    crudos = {}
    escalas = {}
    for m in ms:
        if not (m["macro"] in ("intro", "bass_drop", "outro") or m["macro"].startswith("hd")):
            continue  # los punks se leen en secciones con groove; en builds todo es "momento"
        vals = []
        for a in range(m["inicio"], m["fin"] + 1, 8):
            b = min(m["fin"], a + 7)
            if b - a + 1 >= 4:
                crudos[(m["macro"], a)] = punks_frase(c, a, b)
                vals.append(crudos[(m["macro"], a)])
        if vals:
            v = np.concatenate(vals)
            # Referencia = el "cuerpo" de la sección (p25): en un drop bien arreglado la mitad de los
            # compases tiene algún momento, así que la mediana ya está "contaminada" de punks.
            base = float(np.percentile(v, 25))
            esc = max(0.5 * float(np.percentile(v, 75) - base), 0.25 * base, 0.75)
            escalas[m["macro"]] = (base, esc)

    out = []
    for m in ms:
        med, mad = escalas.get(m["macro"], (0.0, 1.0))
        frases = []
        bloques = []
        for a in range(m["inicio"], m["fin"] + 1, 8):
            b = min(m["fin"], a + 7)
            fr = {"inicio": a + 1, "fin": b + 1, "compases": b - a + 1}
            raw = crudos.get((m["macro"], a))
            if raw is not None:
                z = (raw - med) / mad
                fr["punks_z"] = {str(i + 1): round(float(v), 2) for i, v in enumerate(z)}
                fr["punks"] = {f"P{i + 1}": ("fuerte" if v >= PUNK_FUERTE else "medio" if v >= PUNK_MEDIO else "")
                               for i, v in enumerate(z)}
            blk = _media(c, a, b)
            if bloques:
                fr["vs_frase_anterior"] = comparar_bloques(bloques[-1], blk)
            bloques.append(blk)
            frases.append(fr)
        # A/B: frases cuyo contenido armónico difiere claramente de la primera.
        if m["macro"].startswith("hd") or m["macro"] == "bass_drop":
            for i, fr in enumerate(frases):
                if i == 0:
                    fr["parte"] = "A"
                    continue
                sim = similitud_croma(c, m["inicio"], fr["inicio"] - 1, fr["compases"])
                fr["similitud_hook_con_frase_1"] = round(sim, 2)
                fr["parte"] = "B" if sim < SIM_B else "A"
        info = {
            "macro": m["macro"], "nombre": nombre_macro(m["macro"]),
            "inicio": m["inicio"] + 1, "fin": m["fin"] + 1, "compases": m["fin"] - m["inicio"] + 1,
            "partes": [{"rol": s.rol, "nombre": NOMBRE_ROL.get(s.rol, s.rol), "inicio": s.inicio + 1,
                        "fin": s.fin + 1, "compases": s.largo} for s in m["segs"]],
            "promedio": _media(c, m["inicio"], m["fin"]),
            "frases": frases,
        }
        if m["macro"].startswith("break") or m["macro"] in ("main_break",) or any(
                s.rol in ("build", "build_lento", "build_rapido", "pipo") for s in m["segs"]):
            info["build"] = ingredientes_build(c, m, eventos)
        out.append(info)
    return out


def ingredientes_build(c: Compases, m: dict, eventos: list[dict]) -> dict:
    segs = m["segs"]
    bs = [s for s in segs if s.rol in ("build", "build_lento", "build_rapido")]
    pipo = [s for s in segs if s.rol == "pipo"]
    if bs:
        a, b = bs[0].inicio, bs[-1].fin
    else:
        a, b = max(m["inicio"], m["fin"] - 7), m["fin"]
    rango = set(range(a + 1, b + 2))

    def en_rango(e):
        return bool(set(range(e["compas"], e.get("fin", e["compas"]) + 1)) & rango)

    rolls = [e for e in eventos if e["tipo"] in ("redoble", "kick_roll") and en_rango(e)]
    risers = [e for e in eventos if e["tipo"] == "riser" and en_rango(e)]
    cortes = [e for e in eventos if e["tipo"] == "corte" and m["fin"] - 1 <= e["compas"] - 1 <= m["fin"] + 1]
    entradas = sorted({e["compas"] for e in eventos if en_rango(e) and e["tipo"] in
                       ("banda", "tops", "tops16", "ganchos", "redoble", "riser", "kick_roll")})
    largo = b - a + 1
    ini_m, fin_m = _media(c, a, min(b, a + 1)), _media(c, max(a, b - 1), b)
    crece_espacio = (fin_m["ancho"] - ini_m["ancho"] >= 0.03)
    # Rep: el contenido armónico se vuelve muy repetitivo beat a beat (célula corta).
    cr = c.beat_croma[a * 4:(b + 1) * 4]
    rep = float(np.mean(np.sum(cr[1:] * cr[:-1], axis=1))) if len(cr) > 2 else 0.0
    cr_prev = c.beat_croma[max(0, m["inicio"] * 4):a * 4]
    rep_prev = float(np.mean(np.sum(cr_prev[1:] * cr_prev[:-1], axis=1))) if len(cr_prev) > 2 else rep
    return {
        "compases_build": [a + 1, b + 1],
        "largo_build": largo,
        "roll": [f"{e['detalle']} (c. {e['compas']}–{e.get('fin', e['compas'])})" for e in rolls],
        "rise": [f"{e['detalle']} (c. {e['compas']}–{e.get('fin', e['compas'])})" for e in risers],
        "grow_probable": bool(crece_espacio),
        "grow_detalle": f"ancho estéreo {ini_m['ancho']:.2f} → {fin_m['ancho']:.2f}",
        "rep_probable": bool(rep >= 0.93 and rep > rep_prev + 0.01),
        "pipo": bool(pipo) or bool(cortes),
        "pipo_detalle": ([f"PIPO c. {s.inicio + 1}–{s.fin + 1}" for s in pipo] +
                         [f"{e['detalle']} (c. {e['compas']}, beat {e['beat']})" for e in cortes]),
        "staging_compases": entradas,
    }


def relaciones(c: Compases, ms: list[dict]) -> dict:
    by = {m["macro"]: m for m in ms}
    rel: dict = {}
    # Contraste de cada break contra el drop anterior.
    contrastes = []
    es_drop = lambda x: x["macro"] == "bass_drop" or x["macro"].startswith("hd")  # noqa: E731
    for i, m in enumerate(ms):
        if not (m["macro"].startswith("break") or m["macro"] == "main_break"):
            continue
        prev = next((ms[j] for j in range(i - 1, -1, -1) if es_drop(ms[j])), None)
        sig = next((ms[j] for j in range(i + 1, len(ms)) if es_drop(ms[j])), None)
        if prev is None and sig is None:
            continue
        partes = [p for p in m["partes"] if p["rol"] in ("break", "basement", "bridge")] or m["partes"][:1]
        q0, q1 = partes[0]["inicio"] - 1, partes[-1]["fin"] - 1
        graves_b = float(np.mean(c.banda_db[0:2, q0:q1 + 1]))
        total_b = float(np.mean(c.total_db[q0:q1 + 1]))
        d = {"break": m["nombre"], "graves_break_db": round(graves_b, 1)}
        if prev is not None:
            a, b = max(prev["inicio"], prev["fin"] - 7) - 1, prev["fin"] - 1
            d["drop_anterior"] = prev["nombre"]
            d["caida_graves_db"] = round(float(np.mean(c.banda_db[0:2, a:b + 1])) - graves_b, 1)
            d["caida_total_db"] = round(float(np.mean(c.total_db[a:b + 1])) - total_b, 1)
        if sig is not None:
            a, b = sig["inicio"] - 1, min(sig["fin"], sig["inicio"] + 7) - 1
            d["drop_siguiente"] = sig["nombre"]
            d["retorno_graves_db"] = round(float(np.mean(c.banda_db[0:2, a:b + 1])) - graves_b, 1)
            d["retorno_total_db"] = round(float(np.mean(c.total_db[a:b + 1])) - total_b, 1)
        d["contraste_db"] = max(d.get("caida_graves_db", -99), d.get("retorno_graves_db", -99))
        contrastes.append(d)
    rel["contraste_breaks"] = contrastes

    hds = [m for m in ms if m["macro"].startswith("hd")]
    pares = []
    for h1, h2 in zip(hds, hds[1:]):
        a1, a2 = h1["inicio"] - 1, h2["inicio"] - 1
        sim = similitud_croma(c, a1, a2, 8)
        p1 = _media(c, a1, min(h1["fin"] - 1, a1 + 7))
        p2 = _media(c, a2, min(h2["fin"] - 1, a2 + 7))
        d = comparar_bloques(p1, p2)
        front = None
        if h1["compases"] >= 16:
            p1b = _media(c, a1 + 8, min(h1["fin"] - 1, a1 + 15))
            v = np.array(list(p2["bandas_db"].values()))
            dist_a = np.linalg.norm(v - np.array(list(p1["bandas_db"].values())))
            dist_b = np.linalg.norm(v - np.array(list(p1b["bandas_db"].values())))
            front = bool(dist_b < dist_a - 0.5)
        pares.append({
            "de": h1["nombre"], "a": h2["nombre"],
            "mismo_hook": round(sim, 2),
            "lectura_hook": ("mismo juguete" if sim >= SIM_MISMO else "parecido" if sim >= SIM_PARECIDO
                             else "hook distinto (¿bait and switch?)"),
            "largo": [h1["compases"], h2["compases"]],
            "primera_frase": d,
            "front_loading_probable": front,
        })
    rel["hook_drops"] = pares

    if "bass_drop" in by and hds:
        bd, h = by["bass_drop"], hds[0]
        p_bd = _media(c, bd["inicio"] - 1, bd["fin"] - 1)
        p_h = _media(c, h["inicio"] - 1, h["fin"] - 1)
        rel["bass_drop_vs_hd1"] = {
            "capa_armonica_db": round(p_h["armonico_db"] - p_bd["armonico_db"], 1),
            "medio_grave_db": round(p_h["bandas_db"]["medio_grave"] - p_bd["bandas_db"]["medio_grave"], 1),
            "brillo_hz": round(p_h["brillo_hz"] - p_bd["brillo_hz"]),
            "lectura": ("el bass drop se guarda espacio (HD1 más lleno/abierto)"
                        if p_h["armonico_db"] - p_bd["armonico_db"] >= 2 or p_h["bandas_db"]["medio_grave"] - p_bd["bandas_db"]["medio_grave"] >= 2
                        else "el bass drop ya está casi tan lleno como el HD1"),
        }
    brs = [m for m in ms if m["macro"].startswith("break") or m["macro"] == "main_break"]
    if len(brs) >= 2:
        b1, bm = brs[0], brs[-1]
        rel["main_break_vs_break_1"] = {
            "largo": [b1["compases"], bm["compases"]],
            "energia_min_db": [round(float(np.min(c.total_db[b1["inicio"] - 1:b1["fin"]])), 1),
                               round(float(np.min(c.total_db[bm["inicio"] - 1:bm["fin"]])), 1)],
            "ingredientes": [_n_ingredientes(b1), _n_ingredientes(bm)],
            "elevado": bm["compases"] > b1["compases"] or _n_ingredientes(bm) > _n_ingredientes(b1),
        }
    return rel


def _n_ingredientes(m: dict) -> int:
    b = m.get("build") or {}
    return int(bool(b.get("roll"))) + int(bool(b.get("rise"))) + int(bool(b.get("grow_probable"))) + \
        int(bool(b.get("rep_probable"))) + int(bool(b.get("pipo")))
