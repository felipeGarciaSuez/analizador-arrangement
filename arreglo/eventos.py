"""Eventos de arrangement detectables en el audio: entradas/salidas, cortes (PIPO), redobles,
risers, movimientos de filtro, apertura estéreo e impactos."""
from __future__ import annotations

import numpy as np

from .compases import NOMBRES_BANDAS, Compases

LECTURA_GROOVE = {
    ("kick", "kick+bajo"): "entra el bajo (bass drop / vuelve el groove completo)",
    ("kick+bajo", "kick"): "sale el bajo",
    ("kick+bajo", "kick HP+bajo"): "high-pass al kick: se van los graves del beat (break / settle)",
    ("kick+bajo", "kick HP"): "high-pass al beat y sale el bajo",
    ("kick HP+bajo", "kick+bajo"): "vuelven los graves completos (drop)",
    ("kick HP", "kick+bajo"): "vuelven kick y bajo completos (drop)",
    ("sin beat", "kick+bajo"): "vuelve todo el groove (drop)",
    ("silencio", "kick+bajo"): "explota el groove después de un corte (drop post-PIPO)",
    ("kick+bajo", "sin beat"): "sale todo el beat (break / cliff dive)",
    ("kick+bajo", "bajo sin kick"): "sale el kick, queda el bajo",
    ("sin beat", "kick HP"): "vuelve el beat con high-pass (pivot del build)",
    ("sin beat", "kick HP+bajo"): "vuelven beat y bajo con high-pass (pivot del build)",
}


def _ev(compas: int, beat: int, tipo: str, detalle: str, valor: float | None = None, fin: int | None = None) -> dict:
    e = {"compas": int(compas), "beat": int(beat), "tipo": tipo, "detalle": detalle}
    if fin is not None:
        e["fin"] = int(fin)
    if valor is not None:
        e["valor"] = round(float(valor), 2)
    return e


def _regresion(y: np.ndarray) -> tuple[float, float]:
    x = np.arange(len(y), dtype=float)
    if len(y) < 3 or np.std(y) < 1e-9:
        return 0.0, 0.0
    a, b = np.polyfit(x, y, 1)
    pred = a * x + b
    ss_res = np.sum((y - pred) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2) + 1e-12
    return float(a), float(1 - ss_res / ss_tot)


def _monotono(y: np.ndarray, signo: int = 1) -> float:
    d = np.diff(y)
    if len(d) == 0:
        return 0.0
    return float(np.mean(signo * d > 0))


def _tramos(mask: np.ndarray) -> list[tuple[int, int]]:
    out, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j + 1 < len(mask) and mask[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def detectar(c: Compases) -> list[dict]:
    ev: list[dict] = []
    n = c.n
    est = c.estados

    # 1) Cambios de estado de los elementos.
    g = est["groove"]
    for k in range(1, n):
        if g[k] != g[k - 1]:
            lectura = LECTURA_GROOVE.get((g[k - 1], g[k]), "cambia el groove")
            ev.append(_ev(k + 1, 1, "groove", f"{g[k - 1]} → {g[k]}: {lectura}"))
    for key, entra, sale in (("tops", "entran los tops (hats/shakers)", "salen los tops"),
                             ("tops16", "entran semicorcheas en los tops (lift de 16avos)",
                              "salen las semicorcheas de los tops")):
        v = est[key]
        for k in range(1, n):
            if v[k] != v[k - 1]:
                ev.append(_ev(k + 1, 1, key, entra if v[k] else sale))
    orden = {"bajo": 0, "medio": 1, "alto": 2}
    gch = est["ganchos"]
    for k in range(1, n):
        if gch[k] != gch[k - 1]:
            sube = orden[gch[k]] > orden[gch[k - 1]]
            ev.append(_ev(k + 1, 1, "ganchos",
                          f"capa armónica (hooks/vocal/synths/pads) {'sube' if sube else 'baja'}: "
                          f"{gch[k - 1]} → {gch[k]}"))

    # 2) Saltos de energía por banda (algo entra o sale en esa zona del espectro).
    umbral = {"sub": 6, "grave": 6, "medio_grave": 5, "medio": 4.5, "medio_agudo": 4.5, "agudo": 5, "aire": 6}
    for bi, nombre in enumerate(NOMBRES_BANDAS):
        x = c.banda_db[bi]
        paso = np.zeros(n)
        for k in range(2, n - 1):
            paso[k] = x[k:k + 2].mean() - x[k - 2:k].mean()
        for k in range(2, n - 1):
            if abs(paso[k]) >= umbral[nombre] and abs(paso[k]) >= abs(paso[k - 1]) and abs(paso[k]) >= abs(paso[k + 1]):
                ev.append(_ev(k + 1, 1, "banda",
                              f"{'entra' if paso[k] > 0 else 'sale'} energía en {nombre} ({paso[k]:+.1f} dB)",
                              paso[k]))

    # 3) Cortes: el patrón se interrumpe (candidatos a PIPO / edits).
    bd, bg, bp, ba = c.beat_db, c.beat_grave_db, c.beat_perc_db, c.beat_armonico_db
    nb = len(bd)
    gap = np.zeros(nb, bool)
    queda = np.zeros(nb)
    for j in range(8, nb):
        ref_t, ref_g, ref_p, ref_a = (np.median(v[j - 8:j]) for v in (bd, bg, bp, ba))
        total_cae = bd[j] < ref_t - 10
        drums_caen = (bp[j] < ref_p - 12) and (bg[j] < ref_g - 15)
        if total_cae or drums_caen:
            gap[j] = True
            queda[j] = ba[j] - ref_a
    for a, b in _tramos(gap):
        largo = b - a + 1
        if largo > 8:
            continue  # más de 2 compases ya no es un corte, es una sección
        comp, beat = a // 4 + 1, a % 4 + 1
        resto = ("queda algo armónico/vocal (¿title line seca?)" if np.mean(queda[a:b + 1]) > -8
                 else "silencio o casi silencio")
        ev.append(_ev(comp, beat, "corte", f"corte del patrón de {largo} beat(s) — {resto}", largo))

    # 4) Redobles (roll) y kick rolls.
    red = np.array([r != "" for r in est["redoble"]])
    rango = {"": 0, "corcheas": 1, "semicorcheas": 2, "fusas": 3}
    for a, b in _tramos(red):
        tipos = [est["redoble"][k] for k in range(a, b + 1)]
        if a == b and tipos[0] == "corcheas":
            continue  # un solo compás en corcheas suele ser el propio groove, no un redoble
        acel = rango[tipos[-1]] > rango[tipos[0]]
        ev.append(_ev(a + 1, 1, "redoble",
                      f"redoble ({' → '.join(dict.fromkeys(tipos))}){' acelerando' if acel else ''}", fin=b + 1))
    for a, b in _tramos(np.array(est["kick_roll"])):
        ev.append(_ev(a + 1, 1, "kick_roll", "kick roll (kicks en corcheas/semicorcheas)", fin=b + 1))

    # 5) Risers / filtros abriéndose: brillo que sube de forma sostenida.
    cen = np.log2(np.maximum(c.beat_centroide, 50))
    hi = c.beat_agudo_db
    cand = []
    for w in (4, 8):
        for e in range(w, n + 1):
            s = e - w
            yc, yh = cen[s * 4:e * 4], hi[s * 4:e * 4]
            sc, rc = _regresion(yc)
            sh, rh = _regresion(yh)
            sube_c = sc * len(yc) >= 0.6 and rc >= 0.6 and _monotono(np.convolve(yc, np.ones(4) / 4, "valid")) >= 0.65
            sube_h = sh * len(yh) >= 8 and rh >= 0.6 and _monotono(np.convolve(yh, np.ones(4) / 4, "valid")) >= 0.65
            if sube_c or sube_h:
                cand.append((s, e, sc * len(yc), sh * len(yh)))
    cand.sort(key=lambda t: (t[1] - t[0]), reverse=True)
    usados = np.zeros(n + 1, bool)
    for s, e, dc, dh in cand:
        if usados[s:e].any():
            continue
        usados[s:e] = True
        ev.append(_ev(s + 1, 1, "riser",
                      f"subida sostenida de brillo (riser / LP abriéndose): {dc:+.2f} oct, agudos {dh:+.1f} dB",
                      dc, fin=e))

    # 6) Graves que se van (o vuelven) de forma gradual: high-pass automatizado.
    gb = c.beat_grave_db
    for w in (4, 8):
        for e in range(w, n + 1, 2):
            s = e - w
            y = gb[s * 4:e * 4]
            sl, r2 = _regresion(y)
            tot = sl * len(y)
            if r2 >= 0.6 and abs(tot) >= 8 and _monotono(np.convolve(y, np.ones(4) / 4, "valid"), int(np.sign(tot))) >= 0.65:
                txt = "los graves se van gradualmente (HP subiendo)" if tot < 0 else "los graves entran gradualmente (HP bajando)"
                if not any(x["tipo"] == "filtro_graves" and x["compas"] <= s + 1 <= x.get("fin", x["compas"]) for x in ev):
                    ev.append(_ev(s + 1, 1, "filtro_graves", f"{txt}: {tot:+.1f} dB", tot, fin=e))

    # 7) Apertura / cierre estéreo.
    an = c.ancho
    for k in range(2, n - 1):
        d = an[k:k + 2].mean() - an[k - 2:k].mean()
        dp = an[k - 1:k + 1].mean() - an[k - 3:k - 1].mean() if k >= 3 else 0
        dn = an[k + 1:k + 3].mean() - an[k - 1:k + 1].mean() if k + 3 <= n else 0
        if abs(d) >= 0.06 and abs(d) >= abs(dp) and abs(d) >= abs(dn):
            ev.append(_ev(k + 1, 1, "estereo", f"{'se abre' if d > 0 else 'se cierra'} el estéreo ({d:+.2f})", d))

    # 8) Sub drops / impactos graves en zonas sin kick.
    for j in range(4, nb - 2):
        k = j // 4
        if g[k] in ("sin beat", "kick HP", "silencio", "kick HP+bajo"):
            if bg[j] - np.median(bg[j - 4:j]) >= 12 and bg[j + 1] < bg[j] and bg[j + 2] < bg[j + 1] + 1:
                ev.append(_ev(k + 1, j % 4 + 1, "impacto", "golpe grave aislado (sub drop / impacto)",
                              bg[j] - np.median(bg[j - 4:j])))

    ev.sort(key=lambda e: (e["compas"], e["beat"]))
    return ev
