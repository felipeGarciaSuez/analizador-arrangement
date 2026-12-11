# Guía de uso

El analizador compara tu track contra un track terminado de referencia y te explica, compás por compás, qué le
falta a la estructura y **qué va a generar** cada cambio en la pista (descanso, tensión, impacto, progreso). Lo usás
hablando con **Claude Code** en la carpeta del repo: Claude corre la herramienta, lee los reportes y te devuelve un
diagnóstico con movidas concretas. Los comandos también se pueden correr a mano (ver [comandos.md](comandos.md)).

## Qué podés hacer

| Quiero... | Pedile a Claude, por ejemplo | Qué te devuelve |
|---|---|---|
| Dejar todo listo la primera vez | *"Arranquemos."* (o *"lo quiero usar en esta compu"*) | La instalación revisada y probada, tu `CLAUDE.local.md` armado con unas preguntas y tu primera referencia guardada. |
| Saber qué le falta a mi track | *"Compará `C:\bounces\mi track v3.wav` con `C:\refs\Artista - Tema.wav`. Siento que el drop no pega."* | Diagnóstico ordenado (fórmula → relaciones → builds → lifts → momentos) y 3–5 movidas con compás, qué generan y cómo lo hace la referencia. |
| Usar el proyecto de Ableton | *"Acá está el proyecto: `C:\...\mi track.als`. ¿Qué le falta a la subida antes del segundo drop?"* | Lo mismo, pero con nombres reales de pistas, clips y automatizaciones: "en el 57 entra el PAD y sale el KICK". |
| Ver la propuesta, compás por compás | *"Armame el mapa de 33 a 96: hoy vs propuesta."* | Una página con lo que suena hoy, lo que cambia, la curva de energía y la grilla de 16avos. |
| Llevar la propuesta a Ableton | *"Pasame el mapeo a Ableton."* | Una **copia** de tu `.als` con pistas `FALTA ·` (marcadores donde va cada elemento) e `IDEA ·` (MIDI con el ritmo). Tu proyecto no se toca. |
| Sumar una referencia a mi biblioteca | *"Agregá esta referencia: `C:\refs\Artista - Tema.wav`, con stems."* | La referencia analizada en `referencias/`, lista para comparar por nombre. |
| Entender un tema terminado | *"Desglosá este track como el video de Max Styler."* | Un desglose compás a compás: qué entra, qué sale, por qué y qué genera. |
| Ver si mejoró mi versión nueva | *"Compará la v4 con la v3 y con la referencia."* | Qué movidas ya están resueltas y cuáles siguen pendientes. |
| Pensar sin archivos | *"Tengo un break de 16 y un build de 8 sin roll, ¿qué le falta?"* | Diagnóstico con la base de conocimiento, sin análisis de audio. |

Si querés que Claude te conozca (tu nombre, tu género, tu jerga, cómo te gustan las recomendaciones), copiá
`CLAUDE.local.ejemplo.md` como `CLAUDE.local.md` y completalo. No se sube al repo.

## Preparar los archivos

- **Tu track**: exportalo desde el **compás 1**, sin silencio adelante. Mejor WAV estéreo a 44,1 kHz (se lee al
  instante); MP3, AIFF, FLAC o WAV a 48 kHz también andan, pero necesitan ffmpeg.
- **La referencia**: el track terminado, en la mejor calidad que tengas. Ideal: mismo subgénero y tempo parecido.
- **El `.als` (Ableton)**: opcional pero muy recomendado. Si ponés **locators** en el arranque de cada sección,
  Claude los usa como secciones exactas. Guardá el proyecto antes de pasarlo.
- La mezcla no tiene que estar terminada: el analizador mira la estructura, no el nivel.

## Flujos de trabajo

### 1. Primer diagnóstico

1. Abrí Claude Code en la carpeta del repo.
2. Pasale las rutas de tu track y de la referencia (o el nombre de una referencia guardada) y contale qué sentís.
3. Claude corre `comparar`, verifica BPM y compás 1, y te pregunta lo que el audio no puede saber ("¿qué entra en el
   65?"). Contestale escuchando el compás puntual.
4. Te devuelve el diagnóstico. El reporte visual queda en `analisis/comparaciones/<tu track>__vs__<referencia>/comparacion.html`.

### 2. Con el proyecto de Ableton

Pasale también el `.als`. Claude corre `als` y cruza lo que mide en el audio con tus pistas reales: qué entra y qué
sale en cada compás, automatizaciones (filtros, sends, volumen), redobles. Es la forma más precisa de trabajar.

### 3. Tu biblioteca de referencias

```bash
.\arreglo.cmd referencia "C:\refs\Artista - Tema.wav" --nombre "Artista - Tema" --stems
```

Con `--stems` separa batería, bajo, voz y otros (hace falta `instalar-stems.cmd`; tarda ~0,6 veces lo que dura el
tema, una sola vez). Con los stems, los mapas muestran 16avo por 16avo qué toca cada cosa en la referencia. Para
entender la referencia en profundidad, pedile a Claude el **desglose** (`referencias/<slug>/desglose.md`).

### 4. El mapa (hoy vs propuesta)

Claude escribe un archivo de propuesta (JSON) y corre `mapa`. Vas a ver:

- **Zonas**: un carril por elemento, compás por compás. *Hoy* (desde tu `.als`), *Propuesta* (lo que cambia) y, si
  hay, las *Referencias* alineadas. Sólido = suena; rayado = elemento que falta (dónde va, no qué sonido); punteado = sale.
- **Tarjetas numeradas**: qué cambia, por qué y qué genera cada movida.
- **Curva de energía**: hoy, propuesta y referencias en la misma escala, con cuántos escalones tiene cada una.
- **Grilla de 16avos**: quién toca en cada 16avo; sirve para ver preguntas y respuestas entre sintes y el bajo.
- **Zoom**: un par de compases beat a beat (un build, un PIPO).
- **Elementos que faltan**: qué rol cumple cada uno y qué carácter debería tener para que lo busques.

Ejemplo para abrir: corré `.\arreglo.cmd mapa ejemplos\mapa\propuesta.json` y abrí `ejemplos\mapa\propuesta.html`.

### 5. El mapeo en Ableton

Claude corre `insertar` y te deja **otro** `.als` al lado del tuyo (por ejemplo `mi track + mapeo.als`) con pistas
nuevas abajo de todo:

- `FALTA · <elemento>`: clips de silencio en cada lugar donde va algo nuevo, con el nombre diciendo qué hace ahí
  ("contesta al chop · beat 2"). Vos buscás el sonido y lo ponés encima.
- `IDEA · <pista>`: una pista MIDI sin instrumento con el ritmo o las notas de la idea. Arrastrá las notas a tu synth.
- `MARCA · <tema>`: marcadores de lo que hay que mover, cortar o copiar en pistas que ya tenés.

Tu proyecto original no se modifica nunca.

### 6. Iterar versiones

Cada vez que exportes una versión nueva, pedí comparar contra la referencia **y** contra la versión anterior:
Claude te dice qué mejoró y qué sigue pendiente.

## Cómo leer los reportes

Cada análisis deja `reporte.md` (texto), `reporte.html` (visual, para abrir en el navegador) y `analisis.json`.

1. **Fórmula detectada**: las secciones (intro, bass drop, breaks, hook drops, main break, outro) con compases y tiempo.
2. **Línea de tiempo**: un carácter por compás. Kick, bajo, tops (hats), ganchos, energía, graves, agudos, ancho,
   tensión, eventos (rolls, risers, cortes, impactos) y punks (momentos en el compás 4 y 8 de cada frase).
3. **Relaciones**: contraste break/drop, si el drop 2 eleva al 1, etc.
4. **Hallazgos**: lo que el analizador sospecha, con prioridad (P1 primero). Son pistas para el diagnóstico, no veredictos.
5. **Detalle por sección**: frases de 8, lifts, build.
6. **Eventos compás a compás**.

La comparación (`comparacion.md` / `.html`) alinea las secciones por función y prioriza las diferencias.

## Corregir BPM, compás 1 o secciones

El reporte dice si BPM y compás 1 fueron detectados. Si no coinciden con tu DAW:

```bash
.\arreglo.cmd analizar "mi track.wav" --bpm 126 --inicio 0.0
.\arreglo.cmd comparar "mi track.wav" "Artista - Tema" --bpm-mio 126 --inicio-mio 0.0
```

Si la segmentación no cierra, escribí un archivo de secciones (una línea por sección, `<compás|m:ss> <macro> [rol]`)
y pasalo con `--secciones` (o `--secciones-mio` / `--secciones-ref`). Ejemplo completo:
[`ejemplos/secciones_londons_on_fire.txt`](../ejemplos/secciones_londons_on_fire.txt). Claude lo arma solo a partir de
los locators del `.als` o de lo que le digas.

## Lo que el análisis no puede saber

El analizador mide energía, ataques, brillo y ancho por compás; no "oye" un vocal ni sabe cómo se llama tu synth.
"+3 dB en medios en el 65" no es lo mismo que "entra un vocal": por eso Claude te pregunta por compases puntuales.
Con el `.als` y con stems, la lectura es mucho más precisa. Detalle: `conocimiento/05-lectura-del-analizador.md`.

## Problemas comunes

| Pasa esto | Hacé esto |
|---|---|
| "Falta instalar la herramienta" | Corré `instalar.cmd` una vez, o decile a Claude *"arranquemos"*. |
| "No encuentro ffmpeg" | `winget install --id Gyan.FFmpeg -e`, cerrá y abrí la terminal. O exportá WAV estéreo a 44,1 kHz. |
| "demucs no está instalado" | Corré `instalar-stems.cmd`. |
| Los stems tardan mucho | Es normal en CPU: ~0,6 veces la duración del tema. Se hace una sola vez por track. |
| El BPM sale mal (grabaciones de sets, temas warpeados) | Pasalo a mano con `--bpm`, con un decimal si hace falta (127.9). |
| El "1" está corrido un beat | Pasá `--inicio` con el segundo exacto del primer downbeat. |
| Las secciones no coinciden con las tuyas | Pasá un archivo de `--secciones` (o poné locators en el `.als`). |
| Después de actualizar el repo algo falla | `git pull`, corré `instalar.cmd` de nuevo y `.venv\Scripts\python.exe pruebas\verificar.py`. Si sigue, abrí un issue. |
