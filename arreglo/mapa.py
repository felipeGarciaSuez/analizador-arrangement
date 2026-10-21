"""Mapa visual de arrangement: lo que suena HOY (desde el .als), la PROPUESTA (cambios con notas de qué se
quiere generar) y las REFERENCIAS alineadas (desde sus stems). Se describe con un archivo de propuesta JSON."""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Peso aproximado de cada rol en la "densidad de elementos" (no es loudness: el track puede no estar mezclado).
PESOS = {"bateria": 0.6, "kick": 3.0, "bajo": 2.0, "voz": 1.2, "hook": 1.1, "fx": 0.5, "auto": 0.0, "nuevo": 0.7}

# Energía estimada: cuánto pesa cada rol en la energía medida de una mezcla de tech house. Calibrado con los stems
# de La La Land y Oldskool: con kick y bajo enteros la mezcla está en 0 dB aunque no haya voz ni synth; con el kick
# en HP y el bajo bajo, cae 6–8 dB aunque la voz esté al frente. Kick + bajo ≈ 90 % de la energía; hats, voces y
# synths casi no la mueven (sí mueven la atención). Se puede pisar por carril con "peso" y "hp_factor".
PESOS_E = {"kick": 0.55, "bajo": 0.25, "bateria": 0.015, "voz": 0.02, "hook": 0.02, "fx": 0.01, "nuevo": 0.01, "auto": 0.0}
HP_E = {"kick": 0.1, "bajo": 0.2}  # cuánto queda de cada rol con el HP del grupo puesto


def _als(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _pistas(als: dict, nombres: list[str]) -> list[dict]:
    """Pistas por nombre. "VOCAL#2" = la segunda pista llamada VOCAL (para nombres repetidos en el .als)."""
    out = []
    for n in nombres:
        base, _, k = n.partition("#")
        mismas = [p for p in als["pistas"] if p["nombre"] == base]
        elegidas = [mismas[int(k) - 1]] if k and int(k) <= len(mismas) else ([] if k else mismas)
        out += [p for p in elegidas if not p["silenciada"] and p not in out]
    return out


def _hoy_carril(als: dict, c: dict, a: int, b: int) -> list[dict]:
    n = b - a + 1
    celdas = [{"e": "off"} for _ in range(n)]
    if "automatizacion" in c:
        au = c["automatizacion"]
        for p in als["pistas"]:
            if p["nombre"] != au["pista"]:
                continue
            for x in p["automatizaciones"]:
                if x["parametro"] == au["parametro"] and x.get("tipo") == "on/off":
                    for d, h in x["encendido"]:
                        h = h if h is not None else b + 1
                        for k in range(a, b + 1):
                            if d - 0.05 <= k and k + 0.5 <= h + 0.05:
                                celdas[k - a] = {"e": "on", "t": au.get("etiqueta", "on")}
        return celdas
    for p in _pistas(als, c.get("pistas", [])):
        if c.get("clip_contiene"):  # solo los clips de un sample (pistas con varios loops distintos)
            for cl in p["clips"]:
                if c["clip_contiene"].lower() not in (cl.get("nombre") or "").lower():
                    continue
                for k in range(a, b + 1):
                    if cl["inicio"] < k + 1 - 1e-6 and cl["fin"] > k + 1e-6:
                        celdas[k - a] = {"e": "on"}
            continue
        for k in range(a, b + 1):
            if k - 1 < len(p["activo"]) and p["activo"][k - 1]:
                celdas[k - a] = {"e": "on"}
    return celdas


def _grillas(bloques: list[dict]) -> list[dict]:
    """Completa las filas de los paneles de grilla que vienen de una referencia (patrones de sus stems)."""
    from . import patrones

    out = []
    for b in bloques:
        if b.get("tipo") != "grilla":
            out.append(b)
            continue
        b = json.loads(json.dumps(b))
        for pan in b["paneles"]:
            if not pan.get("ref"):
                continue
            pat = patrones.cargar(pan["ref"])
            for f in pan["filas"]:
                if "fuente" in f and "celdas" not in f:
                    f["celdas"] = patrones.celdas(pat, f["fuente"], pan["desde"], pan["compases"], f.get("modo", "auto"))
        out.append(b)
    return out


def _aplicar(celdas: list[dict], cambios: list[dict], cid: str, a: int) -> list[dict]:
    out = [dict(x) for x in celdas]
    for ch in cambios:
        if ch["carril"] != cid:
            continue
        for k in range(ch["desde"], ch["hasta"] + 1):
            i = k - a
            if 0 <= i < len(out):
                if ch["estado"] == "off":
                    out[i] = {"e": "sale"} if celdas[i]["e"] == "on" else {"e": "off"}
                else:
                    out[i] = {"e": ch["estado"], "t": ch.get("etiqueta", ""), "n": ch.get("nota")}
                    if "hp" in ch:  # HP parcial (0–1), para dibujar una rampa de filtro
                        out[i]["hp"] = ch["hp"]
    return out


def _ref(slug: str, offset: int, a: int, b: int) -> dict:
    base = RAIZ / "referencias" / slug
    mix = json.loads((base / "analisis.json").read_text(encoding="utf-8"))
    st = {s: json.loads((base / "stems_analisis" / s / "analisis.json").read_text(encoding="utf-8"))
          for s in ("drums", "bass", "other", "vocals")}
    mx = {s: max(v["compases"]["energia_db"]) for s, v in st.items()}

    def val(s, key, k):
        arr = st[s]["compases"][key]
        return arr[k] if 0 <= k < len(arr) else None

    filas = {"kick": [], "hats": [], "roll": [], "bajo": [], "synth": [], "voz": [], "fx": []}
    energia, compas_ref = [], []
    emx = max(mix["compases"]["energia_db"])
    ev = {}
    for e in mix["eventos"]:
        for k in range(e["compas"], e.get("fin", e["compas"]) + 1):
            ev.setdefault(k, set()).add(e["tipo"])
    for tu in range(a, b + 1):
        rc = tu - offset  # compás de la referencia
        k = rc - 1
        compas_ref.append(rc)
        if k < 0 or k >= mix["grilla"]["n_compases"]:
            for f in filas.values():
                f.append({"e": "off"})
            energia.append(None)
            continue
        g = val("drums", "groove", k) or ""
        filas["kick"].append({"e": "fuerte"} if g.startswith("kick") and "HP" not in g else
                             {"e": "suave", "t": "HP"} if "HP" in g else {"e": "off"})
        t16 = val("drums", "tops16", k) or (mix["compases"]["tops16"][k] if k < len(mix["compases"]["tops16"]) else False)
        filas["hats"].append({"e": "fuerte", "t": "16"} if t16 else {"e": "suave"} if val("drums", "tops", k) else {"e": "off"})
        red = (val("drums", "redoble", k) or "") or ("R" if "redoble" in ev.get(rc, set()) else "")
        filas["roll"].append({"e": "fuerte", "t": "roll"} if red else {"e": "off"})
        bd = (val("bass", "energia_db", k) or -120) - mx["bass"]
        filas["bajo"].append({"e": "fuerte"} if bd >= -8 else {"e": "suave"} if bd >= -32 else {"e": "off"})
        od = (val("other", "energia_db", k) or -120) - mx["other"]
        an = val("other", "ancho", k) or 0
        cel = {"e": "fuerte"} if od >= -6 else {"e": "suave"} if od >= -16 else {"e": "off"}
        if cel["e"] != "off":
            cel["t"] = "ancho" if an >= 0.45 else ("mono" if an <= 0.15 else "")
            cel["v"] = round(an, 2)
        filas["synth"].append(cel)
        vd = (val("vocals", "energia_db", k) or -120) - mx["vocals"]
        filas["voz"].append({"e": "fuerte"} if vd >= -9 else {"e": "suave"} if vd >= -20 else {"e": "off"})
        tipos = ev.get(rc, set())
        fx = "impacto" if "impacto" in tipos else "corte" if "corte" in tipos else "riser" if "riser" in tipos else ""
        filas["fx"].append({"e": "fuerte", "t": fx} if fx else {"e": "off"})
        energia.append(max(0.0, min(1.0, (mix["compases"]["energia_db"][k] - emx + 14) / 14)))
    nombres = {"kick": ("KICK", "kick"), "hats": ("HATS", "bateria"), "roll": ("ROLLS", "bateria"),
               "bajo": ("BAJO", "bajo"), "synth": ("SYNTH / OTROS", "hook"), "voz": ("VOZ", "voz"),
               "fx": ("FX (riser · impacto)", "fx")}
    return {"carriles": [{"nombre": nombres[k][0], "rol": nombres[k][1], "celdas": v} for k, v in filas.items()],
            "energia": energia, "compas_ref": compas_ref}


def _densidad(carriles: list[dict]) -> list[float]:
    n = len(carriles[0]["celdas"]) if carriles else 0
    out = []
    for i in range(n):
        s = 0.0
        hp = any(c["rol"] == "auto" and c["celdas"][i]["e"] in ("on", "mod", "new") for c in carriles)
        for c in carriles:
            e = c["celdas"][i]["e"]
            if e in ("on", "mod", "new"):
                w = PESOS.get(c["rol"], 0.5)
                if hp and c.get("grupo_hp"):
                    w *= 0.4  # con el HP del grupo, kick y bajos pesan mucho menos
                s += w
        out.append(s)
    return out


def _energia(carriles: list[dict], spec_carriles: dict) -> list[float]:
    """Energía estimada por compás (potencia relativa). El HP del grupo puede venir parcial: celda con "hp" 0–1."""
    n = len(carriles[0]["celdas"]) if carriles else 0
    out = []
    for i in range(n):
        hp = 0.0
        for c in carriles:
            if c["rol"] == "auto":
                cel = c["celdas"][i]
                if cel["e"] in ("on", "mod", "new"):
                    hp = max(hp, float(cel.get("hp", 1.0)))
        s = 0.0
        for c in carriles:
            e = c["celdas"][i]["e"]
            if e not in ("on", "mod", "new") or c["rol"] == "auto":
                continue
            sc = spec_carriles.get(c["nombre"], {})
            w = sc.get("peso", PESOS_E.get(c["rol"], 0.01))
            if hp and c.get("grupo_hp"):
                f = sc.get("hp_factor", HP_E.get(c["rol"], 1.0))
                w *= 1 - hp * (1 - f)
            s += w
        out.append(s)
    return out


def _a_curva(x: float, ref: float) -> float:
    """Potencia relativa → 0–1 con la misma escala que las referencias (0 dB = 1, −14 dB = 0)."""
    if x <= 0 or ref <= 0:
        return 0.0
    import math
    return max(0.0, min(1.0, (10 * math.log10(x / ref) + 14) / 14))


def _escalones(v: list, umbral: float = 0.15) -> int:
    """Cambios de energía de un compás al siguiente de más de ~2 dB (0.15 en la escala 0–1)."""
    n = 0
    for a, b in zip(v, v[1:]):
        if a is not None and b is not None and abs(b - a) >= umbral:
            n += 1
    return n


def construir(spec: dict) -> dict:
    als = _als(RAIZ / spec["als"])
    zonas = []
    for z in spec["zonas"]:
        a, b = z["desde"], z["hasta"]
        hoy = [{"nombre": c["nombre"], "rol": c["rol"], "grupo_hp": c.get("grupo_hp", False),
                "celdas": _hoy_carril(als, c, a, b)} for c in spec["carriles"] if not c.get("solo_propuesta")]
        prop = []
        for c in spec["carriles"]:
            base = _hoy_carril(als, c, a, b) if not c.get("solo_propuesta") else [{"e": "off"} for _ in range(b - a + 1)]
            celdas = _aplicar(base, z.get("cambios", []), c["id"], a)
            if c.get("solo_propuesta") and all(x["e"] == "off" for x in celdas):
                continue
            prop.append({"nombre": c["nombre"], "rol": c["rol"], "grupo_hp": c.get("grupo_hp", False), "celdas": celdas})
        hoy = [c for c in hoy if any(x["e"] != "off" for x in c["celdas"]) or c["rol"] == "auto"]
        nombres_hoy = {c["nombre"] for c in hoy}
        prop = [c for c in prop if c["nombre"] in nombres_hoy or any(x["e"] != "off" for x in c["celdas"])]
        if spec.get("modelo_energia") == "estimada":
            por_nombre = {c["nombre"]: c for c in spec["carriles"]}
            eh, ep = _energia(hoy, por_nombre), _energia(prop, por_nombre)
            ref_e = max(eh + ep) or 1
            curva_h, curva_p = [_a_curva(x, ref_e) for x in eh], [_a_curva(x, ref_e) for x in ep]
            titulo_e = "energía estimada (kick y bajo pesan ~90 %)"
        else:
            dh, dp = _densidad(hoy), _densidad(prop)
            mx = max(dh + dp) or 1
            curva_h, curva_p = [x / mx for x in dh], [x / mx for x in dp]
            titulo_e = "densidad de elementos (aprox.)"
        mapas = []
        for r in z.get("referencias", []):
            ref = _ref(r["slug"], r["offset"], a, b)
            mapas.append({"tipo": "ref", "titulo": r["titulo"], "subtitulo": r.get("subtitulo", ""),
                          "secciones": r.get("secciones", []), "carriles": ref["carriles"],
                          "energia": ref["energia"], "energia_titulo": "energía real de la mezcla",
                          "compas_ref": ref["compas_ref"]})
        mapas.append({"tipo": "hoy", "titulo": "Hoy (tu .als)", "secciones": z.get("secciones_hoy", []),
                      "carriles": hoy, "energia": curva_h, "energia_titulo": titulo_e})
        mapas.append({"tipo": "propuesta", "titulo": "Propuesta", "secciones": z.get("secciones_propuesta", []),
                      "carriles": prop, "energia": curva_p, "energia_titulo": titulo_e})
        zonas.append({"id": z["id"], "titulo": z["titulo"], "intro": z.get("intro", ""), "desde": a, "hasta": b,
                      "mapas": mapas, "notas": z.get("notas", [])})
    # Bloques "curvas": las energías de una zona superpuestas, con cuántos escalones tiene cada una.
    bloques = _grillas(spec.get("bloques", []))
    for bl in bloques:
        if bl.get("tipo") != "curvas":
            continue
        z = next(z for z in zonas if z["id"] == bl["zona"])
        bl["desde"], bl["hasta"] = z["desde"], z["hasta"]
        bl["series"] = []
        for m in z["mapas"]:
            vals = list(m["energia"])
            corte = bl.get("recortar", {}).get(m["titulo"])  # p. ej. una referencia que ya entró en su main break
            if corte:
                vals = [v if z["desde"] + i <= corte else None for i, v in enumerate(vals)]
            bl["series"].append({"nombre": m["titulo"] + (f" (hasta su main break, tu {corte})" if corte else ""),
                                 "tipo": m["tipo"], "valores": vals, "escalones": _escalones(vals),
                                 "medida": "real" if m["tipo"] == "ref" else "estimada"})
        bl["secciones"] = next((m["secciones"] for m in z["mapas"] if m["tipo"] == "propuesta"), [])
    return {"titulo": spec["titulo"], "subtitulo": spec.get("subtitulo", ""), "intro": spec.get("intro", ""),
            "zonas": zonas, "bloques": bloques}


def html(spec_path: str | Path, documento_completo: bool = False) -> str:
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    data = construir(spec)
    tpl = (Path(__file__).parent / "plantilla_mapa.html").read_text(encoding="utf-8")
    out = tpl.replace("__TITULO__", spec.get("titulo_pagina", spec["titulo"])).replace(
        "__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    if documento_completo:
        out = ("<!doctype html>\n<html lang=\"es\">\n<head>\n<meta charset=\"utf-8\">\n"
               "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
               "</head>\n<body>\n" + out + "\n</body>\n</html>\n")
    return out
