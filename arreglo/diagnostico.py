"""Hallazgos automáticos según el método (fórmula → relaciones → A/B → CLT → momentos) y comparación
contra una referencia. Los hallazgos son puntos de partida: Claude los interpreta con la base de conocimiento."""
from __future__ import annotations

ROLES_FORMULA = ["intro", "bass_drop", "break_1", "hd1", "main_break", "hd2", "outro"]
NOMBRES = {"intro": "Intro", "bass_drop": "Bass drop", "break_1": "Break 1", "hd1": "Hook drop 1",
           "main_break": "Main break & build", "hd2": "Hook drop 2", "outro": "Outro"}


def _h(prioridad: int, nivel: str, seccion: str, compas: int | None, concepto: str, detalle: str,
       sugerencia: str) -> dict:
    return {"prioridad": prioridad, "nivel": nivel, "seccion": seccion, "compas": compas,
            "concepto": concepto, "detalle": detalle, "sugerencia": sugerencia}


def _por_macro(a: dict) -> dict:
    return {m["macro"]: m for m in a["secciones"]}


def hallazgos(a: dict) -> list[dict]:
    out: list[dict] = []
    ms = a["secciones"]
    by = _por_macro(a)

    # --- Nivel 1: fórmula
    intro = by.get("intro")
    if intro is None:
        out.append(_h(3, "fórmula", "Intro", 1, "DJ-friendliness",
                      "El track no tiene una intro con solo batería: arranca directamente con groove completo o hooks.",
                      "Sumá 16–32 compases de beat mezclable (kick claro, 1–2 detalles únicos, sin hooks)."))
    elif intro["compases"] < 16:
        out.append(_h(3, "fórmula", "Intro", 1, "DJ-friendliness",
                      f"La intro dura {intro['compases']} compases (la referencia del método usa 16).",
                      "Extendé la intro a 16 compases (o 32 para extended mix) con el beat solo."))
    hds = [m for m in ms if m["macro"].startswith("hd")]
    brs = [m for m in ms if m["macro"].startswith("break") or m["macro"] == "main_break"]
    if hds and not any(b["inicio"] < hds[0]["inicio"] for b in brs):
        out.append(_h(2, "fórmula", hds[0]["nombre"], hds[0]["inicio"], "Groove y hooks separados / build",
                      "El primer hook drop llega sin un break previo: no hubo tensión ni presentación del hook.",
                      "Antes del HD1 armá un break 1: HP al beat (dar descanso), presentar el hook/vocal, "
                      "build con rep/roll/rise/grow y PIPO."))
    if "bass_drop" not in by and hds:
        out.append(_h(3, "fórmula", "Bass drop", None, "Presentar el groove por separado",
                      "No se detecta un bass drop (groove completo sin hooks antes del primer break).",
                      "Considerá 16 compases de kick + bajo (bajo un poco más cerrado que en el drop) antes del break 1: "
                      "el cuerpo aprende el groove y el hook llega después con más impacto."))
    if len(hds) == 1:
        out.append(_h(4, "fórmula", "Hook drop 2", None, "Fórmula HD2",
                      "Hay un solo hook drop.",
                      "La fórmula HD2 agrega main break & build + hook drop 2: dar → quitar → devolver."))
    outro = by.get("outro")
    if outro is None or outro["compases"] < 16:
        largo = 0 if outro is None else outro["compases"]
        out.append(_h(3, "fórmula", "Outro", None if outro is None else outro["inicio"], "DJ-friendliness",
                      f"Outro de {largo} compases.",
                      "Dejá 16–32 compases de salida: primero se van los hooks, después el bajo, queda el kick."))
    for m in ms:
        if m["compases"] % 4 != 0 and m["macro"] not in ("outro",):
            out.append(_h(4, "fórmula", m["nombre"], m["inicio"], "Grilla de 8",
                          f"{m['nombre']} dura {m['compases']} compases (no es múltiplo de 4).",
                          "Si no es una decisión consciente (como la cola de London's On Fire), ajustá a 8/16/24/32: "
                          "un largo raro desfasa la grilla del DJ. (Puede ser un error de detección: verificalo.)"))

    # --- Nivel 2: relaciones
    rel = a.get("relaciones", {})
    for cb in rel.get("contraste_breaks", []):
        if cb["contraste_db"] < 8:
            partes = []
            if "caida_graves_db" in cb:
                partes.append(f"al entrar desde {cb['drop_anterior']} los graves bajan {cb['caida_graves_db']} dB")
            if "retorno_graves_db" in cb:
                partes.append(f"al volver en {cb['drop_siguiente']} suben {cb['retorno_graves_db']} dB")
            out.append(_h(1 if cb["contraste_db"] < 4 else 2, "relaciones", cb["break"], None,
                          "Dar un descanso (break) / contraste",
                          f"{cb['break']}: " + "; ".join(partes) + ".",
                          "Sacá los graves de verdad en el break (HP al beat y al bajo, o sacá el kick): "
                          "que la gente deje de bailar a fondo y preste atención al hook. Así el retorno del drop pega."))
    for p in rel.get("hook_drops", []):
        if p["mismo_hook"] < 0.45:
            out.append(_h(2, "relaciones", p["a"], None, "Dar → quitar → devolver (bait and switch)",
                          f"El contenido armónico/melódico de {p['a']} se parece poco a {p['de']} "
                          f"(similitud {p['mismo_hook']}).",
                          "El drop 2 tiene que devolver el mismo juguete. La novedad va en capas (front-loading, "
                          "lift de 16avos), no en reemplazar el hook protagonista."))
        if p["primera_frase"]["lectura"].startswith("igual") and not p.get("front_loading_probable"):
            out.append(_h(2, "relaciones", p["a"], None, "Elevation del drop 2",
                          f"La primera frase de {p['a']} es prácticamente igual a la de {p['de']}.",
                          "Elevá sin cambiar el hook: traé desde el compás 1 el elemento que en el drop 1 llegaba "
                          "en el lift (front-loading), sumá un shaker/hat en 16avos o una capa sutil."))
    bvh = rel.get("bass_drop_vs_hd1")
    if bvh and "casi tan lleno" in bvh["lectura"]:
        out.append(_h(3, "relaciones", "Bass drop", by["bass_drop"]["inicio"], "Guardar espacio para desarrollar",
                      "El bass drop está casi tan lleno como el hook drop 1.",
                      "Cerrá un poco el filtro del bajo y dejá los hooks para el HD1: el drop principal tiene que "
                      "ser el 'full development'."))
    mvb = rel.get("main_break_vs_break_1")
    if mvb and not mvb["elevado"]:
        out.append(_h(3, "relaciones", "Main break & build", None, "Main break elevado sobre el break 1",
                      f"El main break ({mvb['largo'][1]} c., {mvb['ingredientes'][1]} ingredientes de build) no supera "
                      f"al break 1 ({mvb['largo'][0]} c., {mvb['ingredientes'][0]} ingredientes).",
                      "Hacelo más grande: las 4 B (bridge → break/showcase → build slow → build fast) y más "
                      "ingredientes (todos los rolls, peak-out riser, PIPO)."))

    # --- Builds
    for m in ms:
        b = m.get("build")
        if not b or not (m["macro"].startswith("break") or m["macro"] in ("main_break", "intro")):
            continue
        if not any(p["rol"] in ("build", "build_lento", "build_rapido", "pipo") for p in m["partes"]):
            continue
        faltan = []
        if not b["roll"]:
            faltan.append("ROLL (snare/tom/kick/crash roll)")
        if not b["rise"]:
            faltan.append("RISE (riser, LP abriéndose)")
        if not b["pipo"]:
            faltan.append("PIPO (corte + title line antes del drop)")
        n_ok = 3 - len(faltan) + int(b["rep_probable"]) + int(b["grow_probable"])
        if faltan:
            extra = "" if b["grow_probable"] else " (Grow tampoco se ve, pero por audio es difícil de medir: verificalo.)"
            out.append(_h(1 if n_ok <= 1 else 2, "build", m["nombre"], b["compases_build"][0],
                          "Rep · Roll · Rise · Grow + PIPO",
                          f"Build c. {b['compases_build'][0]}–{b['compases_build'][1]}: no se detecta "
                          + "; ".join(faltan) + "." + extra,
                          "Elegí del menú lo que falte, escalonado cada 4 compases (staging). Cerrá con un corte de "
                          "1 beat a 2 compases y la frase más memorable en seco (PIPO)."))

    # --- CLT y momentos dentro de los drops
    for m in ms:
        if not (m["macro"].startswith("hd") or m["macro"] == "bass_drop"):
            continue
        frs = m["frases"]
        if len(frs) >= 2 and "vs_frase_anterior" in frs[1] and frs[1]["vs_frase_anterior"]["lectura"].startswith("igual"):
            out.append(_h(2 if m["macro"] in ("hd1", "bass_drop") else 3, "CLT", m["nombre"], frs[1]["inicio"],
                          "Lift (historia Chill → Lift)",
                          f"La 2ª frase de 8 de {m['nombre']} (c. {frs[1]['inicio']}) no suma nada sobre la 1ª.",
                          "Levantá en el compás 1 de la 2ª frase: vox rep, percusión de sound design en un hueco del P4, "
                          "open hat más grande, capa de bajo. Si ese elemento ya apareció antes → foreshadowing."))
        if m["compases"] >= 24 and m["macro"].startswith("hd") and all(f.get("parte", "A") == "A" for f in frs):
            out.append(_h(5, "A/B", m["nombre"], m["inicio"], "Sección B",
                          f"{m['nombre']} dura {m['compases']} compases sin una parte B clara.",
                          "Opcional: una B de 8 donde otro hook toma el protagonismo (como el SD crazy de London's On Fire)."))
        sin_p8 = [f for f in frs if f.get("punks") and f["compases"] == 8 and not f["punks"].get("P8")]
        sin_p4 = [f for f in frs if f.get("punks") and f["compases"] == 8 and not f["punks"].get("P4")]
        con_punks = [f for f in frs if f.get("punks") and f["compases"] == 8]
        if con_punks and len(sin_p8) == len(con_punks) and len(sin_p4) == len(con_punks):
            out.append(_h(2 if m["macro"].startswith("hd") else 4, "momentos", m["nombre"], m["inicio"], "Punks (P4 / P8)",
                          f"En {m['nombre']} no se detectan momentos en el P4 ni en el P8 de ninguna frase.",
                          "Armá la gramática de cada frase de 8: P8 cluster (HP al beat + vocal/stab + reverse), "
                          "P4 cluster chico (skippy, doble golpe de bajo, sound 2), splash en P2/P6."))
        else:
            for f in sin_p8:
                out.append(_h(3, "momentos", m["nombre"], f["fin"], "P8 (punto final de la frase)",
                              f"Frase c. {f['inicio']}–{f['fin']}: no se detecta nada en el P8.",
                              "El P8 es el momento más importante de la frase: un edit, HP al beat, un vocal, un stab "
                              "que corte el bajo, un reverse."))
    out.sort(key=lambda h: (h["prioridad"], h["compas"] or 0))
    return out


# ---------------------------------------------------------------------------------------------
# Comparación

def _clave(macro: str, a: dict) -> str:
    """Normaliza las macros a la fórmula HD2 para poder alinear dos tracks."""
    brs = [m["macro"] for m in a["secciones"] if m["macro"].startswith("break") or m["macro"] == "main_break"]
    if macro.startswith("break") and brs:
        if macro == brs[0]:
            return "break_1"
        if macro == brs[-1]:
            return "main_break"
    if macro.startswith("hd"):
        hds = [m["macro"] for m in a["secciones"] if m["macro"].startswith("hd")]
        if len(hds) >= 2 and macro == hds[-1]:
            return "hd2"
        if macro == hds[0]:
            return "hd1"
    return macro


def alinear(mio: dict, ref: dict) -> list[dict]:
    km = {}
    for m in mio["secciones"]:
        km.setdefault(_clave(m["macro"], mio), m)
    kr = {}
    for m in ref["secciones"]:
        kr.setdefault(_clave(m["macro"], ref), m)
    claves = [k for k in ROLES_FORMULA if k in km or k in kr]
    extra = [k for k in list(kr) + list(km) if k not in ROLES_FORMULA and k not in claves]
    return [{"clave": k, "nombre": NOMBRES.get(k, k), "ref": kr.get(k), "mio": km.get(k)}
            for k in claves + list(dict.fromkeys(extra))]


def _t(compas: int, a: dict) -> str:
    s = max(0.0, (compas - 1) * a["grilla"]["compas_s"] + a["grilla"]["t_primer_compas"])
    return f"{int(s // 60)}:{int(s % 60):02d}"


def comparar(mio: dict, ref: dict) -> dict:
    filas = alinear(mio, ref)
    hall: list[dict] = []
    tabla = []
    max_m = max(m["promedio"]["total_db"] for m in mio["secciones"])
    max_r = max(m["promedio"]["total_db"] for m in ref["secciones"])
    for f in filas:
        r, m = f["ref"], f["mio"]
        fila = {"seccion": f["nombre"], "ref": None, "mio": None, "diferencias": []}
        if r:
            fila["ref"] = {"compases": f"{r['inicio']}–{r['fin']}", "largo": r["compases"], "tiempo": _t(r["inicio"], ref),
                           "energia_rel_db": round(r["promedio"]["total_db"] - max_r, 1)}
        if m:
            fila["mio"] = {"compases": f"{m['inicio']}–{m['fin']}", "largo": m["compases"], "tiempo": _t(m["inicio"], mio),
                           "energia_rel_db": round(m["promedio"]["total_db"] - max_m, 1)}
        if r and not m:
            prio = 1 if f["clave"] in ("break_1", "hd1", "main_break") else 2
            hall.append(_h(prio, "fórmula", f["nombre"], None, "Fórmula",
                           f"La referencia tiene {f['nombre']} (c. {r['inicio']}–{r['fin']}, {r['compases']} compases) "
                           "y tu track no.",
                           f"Mirá qué hace la referencia en esa sección (rol: {', '.join(p['nombre'] for p in r['partes'])}) "
                           "y si tiene sentido para tu idea."))
        if r and m:
            d_largo = m["compases"] - r["compases"]
            if abs(d_largo) >= 8:
                fila["diferencias"].append(f"largo {d_largo:+d} compases")
                hall.append(_h(3, "fórmula", f["nombre"], m["inicio"], "Duración de secciones",
                               f"{f['nombre']}: {m['compases']} compases en tu track vs {r['compases']} en la referencia.",
                               "Revisá si la sección cumple su función en menos/más tiempo (¿le falta un lift o una B? "
                               "¿se estira sin desarrollo?)."))
            de = (m["promedio"]["total_db"] - max_m) - (r["promedio"]["total_db"] - max_r)
            if abs(de) >= 3:
                fila["diferencias"].append(f"energía relativa {de:+.1f} dB vs ref")
            for k in ("tops16", "ancho"):
                dv = m["promedio"][k] - r["promedio"][k]
                if k == "tops16" and abs(dv) >= 0.4:
                    fila["diferencias"].append(f"16avos en tops {'más' if dv > 0 else 'menos'} presentes")
                if k == "ancho" and abs(dv) >= 0.04:
                    fila["diferencias"].append(f"{'más' if dv > 0 else 'menos'} ancho estéreo ({dv:+.2f})")
            # CLT: lift en la 2ª frase
            if f["clave"] in ("bass_drop", "hd1", "hd2") and len(r["frases"]) >= 2 and len(m["frases"]) >= 2:
                lr = r["frases"][1].get("vs_frase_anterior", {})
                lm = m["frases"][1].get("vs_frase_anterior", {})
                if lr.get("suma") and not lm.get("suma"):
                    hall.append(_h(2, "CLT", f["nombre"], m["frases"][1]["inicio"], "Lift",
                                   f"En la referencia la 2ª frase de {f['nombre']} levanta ({', '.join(lr['suma'])}); "
                                   "en tu track no se suma nada.",
                                   "Sumá un elemento en el compás 1 de la 2ª frase (vox rep, SD perc, drum lift)."))
            # Momentos: P8 / P4
            if f["clave"] in ("hd1", "hd2", "bass_drop"):
                def cuenta(sec, p):
                    return sum(1 for fr in sec["frases"] if fr.get("punks", {}).get(p))
                for p in ("P8", "P4"):
                    cr_, cm_ = cuenta(r, p), cuenta(m, p)
                    if cr_ > cm_:
                        fila["diferencias"].append(f"{p}: ref {cr_} frases con momento, vos {cm_}")
                        hall.append(_h(3 if p == "P8" else 4, "momentos", f["nombre"], m["inicio"], f"Punks ({p})",
                                       f"La referencia marca el {p} en {cr_} frase(s) de {f['nombre']}; tu track en {cm_}.",
                                       "Ver en la referencia qué cluster usa en ese punto y armar el tuyo "
                                       "(sandbox: el lugar es fijo, el sonido es tuyo)."))
            # Build
            br, bm = r.get("build"), m.get("build")
            if br and bm:
                faltan = []
                for k, nom in (("roll", "roll"), ("rise", "rise"), ("pipo", "PIPO")):
                    if br[k] and not bm[k]:
                        faltan.append(nom)
                if br["rep_probable"] and not bm["rep_probable"]:
                    faltan.append("rep (probable)")
                if faltan:
                    fila["diferencias"].append("al build le falta: " + ", ".join(faltan))
                    hall.append(_h(1 if "PIPO" in faltan or len(faltan) >= 2 else 2, "build", f["nombre"],
                                   bm["compases_build"][0], "Rep · Roll · Rise · Grow + PIPO",
                                   f"La referencia usa {', '.join(faltan)} en su build y el tuyo no.",
                                   "Referencia: " + "; ".join((br["roll"] + br["rise"] + br["pipo_detalle"])[:4])))
                if bm["largo_build"] < br["largo_build"] - 4:
                    fila["diferencias"].append(f"build más corto ({bm['largo_build']} vs {br['largo_build']} c.)")
        tabla.append(fila)

    # Relaciones
    rr, rm = ref.get("relaciones", {}), mio.get("relaciones", {})
    for cr_ in rr.get("contraste_breaks", []):
        cm_ = next((x for x in rm.get("contraste_breaks", []) if x["break"] == cr_["break"]), None)
        if cm_ and cr_["contraste_db"] - cm_["contraste_db"] >= 6:
            hall.append(_h(1, "relaciones", cr_["break"], None, "Contraste break / drop",
                           f"En la referencia los graves cambian {cr_['contraste_db']} dB entre {cr_['break']} y su drop; "
                           f"en tu track {cm_['contraste_db']} dB.",
                           "Tu break no 'da descanso' tanto como la referencia: más HP / sacá el kick o el bajo, "
                           "y que vuelvan de golpe en el 1 del drop."))
    hr = rr.get("hook_drops", [])
    hm = rm.get("hook_drops", [])
    if hr and hm:
        er, em = hr[-1]["primera_frase"], hm[-1]["primera_frase"]
        if er.get("suma") and not em.get("suma"):
            hall.append(_h(2, "relaciones", "Hook drop 2", None, "Elevation del drop 2",
                           f"La referencia eleva el HD2 sobre el HD1 ({', '.join(er['suma'])}); tu HD2 no suma nada.",
                           "Front-loading del lift del HD1 + una capa de 16avos o similar."))
    hall.sort(key=lambda h: (h["prioridad"], h["compas"] or 0))
    return {"tabla": tabla, "hallazgos": hall,
            "resumen": {
                "mio": {"bpm": mio["grilla"]["bpm"], "compases": mio["grilla"]["n_compases"], "duracion": mio["duracion_s"]},
                "ref": {"bpm": ref["grilla"]["bpm"], "compases": ref["grilla"]["n_compases"], "duracion": ref["duracion_s"]},
            }}
