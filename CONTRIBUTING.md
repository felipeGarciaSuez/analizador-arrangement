# Cómo proponer cambios

Cualquier cambio entra por un **pull request (PR)**: nadie empuja directo a `main`. Así cada cambio se revisa, la
prueba automática corre sola y queda registrado por qué se hizo.

## El circuito

1. **Traé lo último y abrí una rama** desde la carpeta del repo:
   ```bash
   git switch main
   git pull
   git switch -c mejora-deteccion-pipo
   ```
2. **Hacé el cambio.** Podés pedírselo a Claude Code en la misma carpeta ("hacé que el reporte marque...").
3. **Corré la prueba** (tarda ~20 s; la primera vez genera los tracks sintéticos):
   ```bash
   .venv\Scripts\python.exe pruebas\verificar.py
   ```
   Tiene que terminar en **Todo OK**.
4. **Subí la rama y abrí el PR**:
   ```bash
   git add -A
   git commit -m "Detecta el PIPO aunque quede el hat"
   git push -u origin mejora-deteccion-pipo
   gh pr create --fill
   ```
   (o desde la web de GitHub, con el botón **Compare & pull request**). Completá la plantilla del PR.
5. En el PR corre la prueba en GitHub (**Pruebas**). Si queda en rojo, abrí el detalle, arreglá y volvé a subir a la
   misma rama: el PR se actualiza solo.
6. Alguien lo revisa, comenta si hace falta y lo mergea.

Con Claude Code también podés pedir todo el circuito: *"armá una rama con este cambio, corré la prueba y abrí el PR"*.

## Reglas

- **Nada de audio ni material personal en el repo**: ni tracks, ni stems, ni proyectos `.als`, ni tu biblioteca de
  `referencias/`, ni `CLAUDE.local.md`. El `.gitignore` ya los deja afuera; si `git status` muestra alguno, no lo agregues.
- **Calibración documentada.** Si cambiás un umbral o cómo se mide algo, anotalo con fecha en
  `conocimiento/05-lectura-del-analizador.md` (sección 8): qué fallaba, con qué tracks (nombre y compás), qué cambiaste
  y cómo lo verificaste. Los tracks sintéticos tienen que seguir dando su verdad (`pruebas/verificar.py`).
- **Cambios de velocidad = mismo resultado.** Si optimizás, `analisis.json` y los reportes tienen que salir idénticos
  byte a byte contra la versión anterior en varios tracks reales. Decí en el PR cómo lo comparaste.
- **Skills en dos lugares.** Las skills se editan en `.claude/skills/` y se copian iguales a `.agents/skills/`
  (la prueba lo revisa).
- **Docs al día.** Si cambia un comando, una opción o el formato de `mapa` / `insertar`, actualizá `docs/` y, si
  Claude lo tiene que saber, `CLAUDE.md`.
- **El método.** En `conocimiento/`, lo marcado **[Z]** viene del video de ZERMELO y no se contradice; lo nuevo va
  como **[+]** (complemento).
- **Estilo.** Español rioplatense en docs y mensajes; en el código, nombres en español y comentarios que expliquen
  el porqué, como el resto del código. Solo Windows.

## Cómo está armado

| Carpeta | Qué hay |
|---|---|
| `arreglo/` | El código: `audio` → `espectro` → `grilla` → `compases` → `eventos` → `secciones` → `diagnostico` → `reporte`; además `als`, `als_insertar`, `stems`, `patrones`, `mapa` (+ plantillas HTML) y `cli`. |
| `conocimiento/` | El método y cómo leer el analizador (lo usa Claude para diagnosticar). |
| `.claude/skills/` | Los flujos paso a paso de Claude (analizar, desglosar referencias). |
| `docs/` | Guía de uso, comandos y formatos. |
| `ejemplos/` | Archivo de secciones, mapa y spec de `insertar` de ejemplo. |
| `pruebas/` | Generador de tracks sintéticos y la prueba de punta a punta. |
