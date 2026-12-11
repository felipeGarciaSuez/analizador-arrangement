---
name: puesta-en-marcha
description: Deja lista una copia recién clonada del analizador, paso a paso. Revisa e instala lo que falta (Python en .venv, ffmpeg, demucs), corre la prueba, arma el CLAUDE.local.md del productor con una entrevista corta, suma su primera referencia y lo deja en la puerta del primer diagnóstico. Usar cuando el productor diga "arranquemos", "¿cómo empiezo?", "lo acabo de clonar", "instalalo", "lo quiero usar en esta compu", o cuando no exista .venv\Scripts\python.exe.
---

# Puesta en marcha

Objetivo: que en una charla el productor pase de "lo acabo de clonar" a su primer diagnóstico. Va en orden, una
cosa por vez. Cada paso se saltea si ya está hecho: el paso 0 lo detecta, así que la skill se puede cortar y retomar
en otra charla (por ejemplo, después de reiniciar Claude Code).

## 0. Ver qué hay (sin preguntar)
Desde la raíz del repo, revisá:
- **Herramienta:** ¿existe `.venv\Scripts\python.exe`?
- **ffmpeg:** `where.exe ffmpeg`.
- **Stems:** ¿existe `.venv\Lib\site-packages\demucs\`?
- **Preferencias:** ¿existe `CLAUDE.local.md`?
- **Biblioteca:** ¿hay carpetas con `analisis.json` en `referencias/`? (El `README.md` no cuenta.)

Contale en 3–4 líneas qué está y qué falta. Si faltan las preferencias y la biblioteca, preguntá primero
**si ya usa el analizador en otra compu** (ver "Si ya lo usa en otra compu"): en ese caso lo suyo se copia, no se
arma de cero.

## 1. Instalar
- **Falta `.venv`:** corré `.\instalar.cmd`. Tarda 1–2 minutos: crea `.venv` en la carpeta del repo con Python 3.12,
  numpy y scipy. Si dice que no encuentra Python ni uv, pasale este comando para que lo corra él en PowerShell
  (winget puede pedir aceptar términos o permisos):
  `winget install --id astral-sh.uv -e`. Después tiene que **cerrar y volver a abrir Claude Code** en la carpeta
  (si no, la terminal no ve `uv`) y decir "arranquemos" de nuevo.
- **ffmpeg:** hace falta para leer MP3, AIFF, FLAC o WAV que no sean estéreo a 44,1 kHz. Las referencias suelen
  venir en MP3, así que casi siempre conviene. Si falta, pasale `winget install --id Gyan.FFmpeg -e` para que lo
  corra él, con el mismo reinicio.
- **Stems (demucs):** separan batería, bajo, voz y otros. Con eso se ve cuándo entra la voz o sale el bajo en la
  referencia, y `mapa` dibuja su grilla de 16avos. Baja ~1 GB y separar un tema tarda ~0,6× lo que dura. **Preguntá
  antes.** Si dice que sí, corré `.\instalar-stems.cmd` en segundo plano y seguí con el paso 3 mientras tanto. Se
  puede instalar después.

## 2. Probar
Corré `.venv\Scripts\python.exe pruebas\verificar.py` (~20 s; la primera vez genera dos tracks sintéticos). Tiene
que terminar en **Todo OK**. Si falla, mostrale el error en una línea y corré `.\instalar.cmd` de nuevo. Si sigue
fallando, que abra un issue en el repo con ese texto. No toques el código.

## 3. Conocer al productor: `CLAUDE.local.md`
Si no existe, hacé **una sola pregunta con todo junto**:
- nombre, género o subgénero, DAW (si es Ableton, qué versión);
- su jerga (cómo le dice al drop, al build, al break);
- cómo le gustan las recomendaciones: la corrección exacta o principios con opciones; si quiere ver grillas de
  16avos; algo que no quiere que le propongas;
- sus referencias de cabecera;
- opcional: el proyecto en el que está (ruta del `.als`) y dónde tiene sus samples.

Escribí `CLAUDE.local.md` con la estructura de `CLAUDE.local.ejemplo.md`, con sus palabras. Lo que no contestó
queda afuera: no inventes. Mostrale el resultado en pocas líneas y aplicalo desde ahora en la charla. Decile que lo
puede editar a mano o pedirte "guardá en mi CLAUDE.local.md que...", y que no se sube al repo.

## 4. Primera referencia
Si `referencias/` está vacía, pedile 1 o 2 temas terminados que quiera usar de modelo: mismo subgénero, tempo
parecido, versión extended y en la mejor calidad que tenga. Guardá cada uno:
```
.\arreglo.cmd referencia "<audio>" --nombre "Artista - Tema" --stems
```
- `--stems` solo si instaló demucs; con stems, corrélo en segundo plano.
- Leé `referencias/<slug>/reporte.md`. Verificá BPM y compás 1, y proponele la fórmula con compases ("veo el drop
  en el 49, ¿es así?"). Si no cierra, corregila con `--secciones` (como en `desglosar-referencia`, paso 2).
- Ofrecé una vez el desglose completo (skill `desglosar-referencia`): lleva una escucha guiada y más tiempo.

Si no tiene ninguna a mano, contale que `conocimiento/02-referencia-londons-on-fire.md` trae el desglose de la
referencia del método, sin audio, para leer.

## 5. Primer diagnóstico
Explicale qué traer:
- el bounce desde el **compás 1**, sin silencio adelante (mejor WAV estéreo a 44,1 kHz);
- si usa Ableton, el `.als` guardado, idealmente con locators en el arranque de cada sección;
- qué siente que falla y en qué parte.

Con eso seguí con la skill `analizar-arrangement`. Si todavía no tiene un track, ofrecele recorrer la referencia
que guardó: su `reporte.html`, qué hace cada sección y qué genera.

## Cierre
Un resumen corto:
- qué quedó instalado y qué no (si dijo que no a stems o ffmpeg);
- qué queda solo en su compu y no se sube: `referencias/`, `analisis/` y `CLAUDE.local.md`;
- cómo actualizar: `git pull` y después `.\instalar.cmd`;
- 3 pedidos de ejemplo, de `docs/guia-de-uso.md`.

## Si ya lo usa en otra compu
Lo suyo no viaja por git. Antes de armar nada, ofrecele copiarlo de la otra compu, a la misma ruta adentro del
repo:
- `referencias/` (pocos MB): su biblioteca, con los patrones de 16avos ya calculados.
- `CLAUDE.local.md`: revisá con él las rutas (discos, proyectos, samples), que pueden no existir en esta compu.
- `analisis/`: sus trabajos. Las carpetas `stems` pesan ~200 MB por tema y se pueden dejar afuera: se vuelven a
  separar si hacen falta. Las rutas absolutas que quedan en los JSON son informativas: la herramienta busca todo
  relativo a la carpeta del repo.
- La memoria de Claude: `%USERPROFILE%\.claude\projects\<ruta>\memory\`, donde `<ruta>` es la del repo con `:` y
  `\` cambiados por `-` (`E:\repos\analizador` → `E--repos-analizador`). Si clonó en otra ruta, el nombre de la
  carpeta cambia.

Después de copiar, volvé al paso 0.

## Reglas
- Antes de instalar algo, decí qué es, cuánto pesa y para qué sirve. `instalar.cmd` lo podés correr (solo escribe
  en `.venv`, adentro del repo); demucs, solo con su sí; los `winget` los corre él.
- Lo que no es imprescindible (ffmpeg, stems, desglose) se ofrece una vez. Si dice que no, seguí y anotalo en el
  cierre.
- No toques el código, la calibración ni los proyectos del productor.
- Si existe `CLAUDE.local.md`, sus preferencias mandan sobre esta skill.
