---
name: analizar-arrangement
description: Analiza el arrangement de un track del productor (audio y/o proyecto .als de Ableton), lo compara contra un track de referencia y explica qué le falta a la estructura, qué genera cada elemento al entrar y al salir, y qué movidas concretas hacer en qué compás. Usar cuando el productor pida analizar o comparar un track, "qué le falta a mi track", "por qué no pega el drop", "le falta movimiento", "revisá la subida/la bajada/el break", o pase un .wav/.mp3/.als.
---

# Analizar y comparar arrangement

Objetivo: un diagnóstico **explicativo** y **accionable**. Cada observación dice dónde (compás), qué pasa, qué
concepto del método aplica, qué hacer y **qué va a generar en el oyente**.

Antes de diagnosticar, tené presentes `conocimiento/01-teoria-arrangement.md`, `03-diagnostico.md` y
`05-lectura-del-analizador.md` (leelos si no están en contexto). La referencia canónica es
`conocimiento/02-referencia-londons-on-fire.md`. Si existe `CLAUDE.local.md`, sus preferencias mandan sobre esta skill.

## 1. Insumos
Pedí lo que falte (una sola pregunta, todo junto):
- **Track del productor**: bounce WAV/MP3 desde su DAW (export desde el compás 1, sin silencio adelante).
- **Referencia**: audio del track terminado, o el nombre de una referencia ya guardada en `referencias/`.
- **Opcional, muy recomendado si usa Ableton**: el `.als` del proyecto (mapa exacto de clips, automatizaciones y
  locators).
- **Opcional**: qué siente que falla y en qué parte; subgénero buscado.

Si el productor solo describe el track en palabras (sin archivos), igual podés diagnosticar con la base de conocimiento:
armá el mapa de secciones con él y aplicá la checklist de `03-diagnostico.md`.

## 2. Correr la herramienta (desde la raíz del proyecto)
```
.\arreglo.cmd comparar "<track del productor>" "<referencia>"
.\arreglo.cmd als "<proyecto.als>"            # si hay proyecto
```
- Si la referencia es nueva y se va a reutilizar: `.\arreglo.cmd referencia "<audio>" --nombre "Artista - Tema"`
  y después comparar contra ese nombre.
- `--stems` separa batería/bajo/voz/otros con demucs (si está instalado con `instalar-stems.cmd`). Vale la pena
  para la referencia cuando importa saber exactamente cuándo entra la voz o sale el bajo; con `referencia --stems`
  quedan además el análisis de cada stem y los patrones de 16avos para los paneles de `mapa`.
- Un análisis tarda ~5–8 s por track (`als` ~1 s; `comparar` con análisis guardados, menos de 1 s). Corrélo en
  segundo plano solo si hay stems: demucs en CPU va a ~0,6× la duración del tema.

## 3. Verificar antes de interpretar
1. **BPM y compás 1**: ¿coinciden con el `.als` / lo que dice el productor? Si no, re-analizá con `--bpm-mio`,
   `--inicio-mio` (y `--...-ref`).
2. **Secciones**: ¿la fórmula detectada tiene sentido con la línea de tiempo (kick/bajo/ganchos/eventos)?
   - Si el `.als` tiene locators, convertilos a un archivo de secciones y re-analizá con `--secciones-mio`.
   - Si no, proponé las secciones al productor ("veo el drop en el 49, ¿es así?") o escribí el archivo vos.
   - Formato: una línea por sección `<compás|m:ss> <macro> [rol]` (ver `ejemplos/secciones_londons_on_fire.txt`).
3. **Hallazgos automáticos**: validá cada uno contra la línea de tiempo. Descartá los que no aplican.

## 4. Diagnosticar en orden (de afuera hacia adentro)
1. **Fórmula**: ¿qué secciones faltan o sobran respecto de la referencia? ¿longitudes múltiplos de 8? ¿intro/outro
   mezclables? ¿cuándo llega el primer hook drop vs la referencia?
2. **Relaciones**: groove y hook ¿presentados por separado? Contraste break/drop (dB de graves). Main break
   ¿elevado sobre el break 1? HD2 ¿mismo juguete + elevation? Bass drop ¿guarda espacio?
3. **A/B**: drops largos ¿tienen una B con otro protagonista?
4. **CLT**: 2ª frase de 8 de cada drop/bass drop ¿lift o igual?
5. **Builds**: rep / roll / rise / grow / PIPO, staging cada 4, peak out.
6. **Momentos**: punks en P8 y P4 (y P1, P2/P6) de cada frase de drop; triggers y chokes (con `.als` se ven por
   nombre; con audio, preguntar en compases puntuales).

Con `.als`: cruzá la tabla "qué entra / qué sale" con las secciones. Ahí se ve el nivel elementos exacto
("en el 33 entran Pad y Vox chop; sale Kick") y las automatizaciones (HP/LP sweeps, throws de reverb = grow).

## 5. Cómo recomendar
- **Mapa de elementos, no órdenes de edición.** El track suele estar sin terminar (sin intro, outro ni loop
  cerrado): en vez de "cortá / mové compases", mostrá qué debería sonar en cada compás. Armá un archivo de
  propuesta (`analisis/<track>/propuesta.json`; formato en `docs/formato-mapa.md`, ejemplo en
  `ejemplos/mapa/propuesta.json`) y generá la vista con `.\arreglo.cmd mapa <propuesta.json>`: hoy (desde el
  `.als`) vs propuesta, con referencias alineadas por stems. Si podés publicar Artifacts, publicá el
  `.artifact.html` (privado) para que lo vea en el panel; si no, pasale la ruta del `.html` para abrir en el navegador.
- **Cada cambio dice qué quiero generar y por qué.** Mecanismo concreto (qué pasa en el cuerpo y en la atención:
  "sin graves la pista no baila, la atención queda libre → ahí va lo principal"), no "genera atención" a secas.
  Y la evidencia: en qué compás de la referencia pasa lo mismo y qué se mide ahí (stem, dB, ancho, brillo).
- **Sin miedo a sumar elementos.** Si falta algo, decilo: qué tipo de elemento, qué función y qué genera.
- **Verificá las referencias en sus stems** antes de afirmar una regla general; si el productor las describe distinto,
  revisá (sus drops finales, por ejemplo, no explotan por la batería).
- **Mezcla sin hacer:** no compares energía en dB del track del productor; solo marcá niveles muy desfasados
  (faders y clip gain del `.als`).
- **Movimiento, no solo capas.** Mostrá la entrada y salida de cada batería, cómo un synth pregunta y
  otro contesta, y qué pasa en los compases pares. Además del mapa por compás, sumá bloques `grilla` (16avos)
  con un par de paneles de las referencias (de sus stems) y tus paneles hoy + propuesta.
- **Explicá qué falta; el sonido lo elige él.** No busques, elijas ni generes samples, efectos, presets ni sintes
  (salvo que lo pida). Por cada elemento que falta: dónde (compás y beat), qué rol cumple (qué pregunta o contesta,
  qué marca), qué genera y qué carácter debería tener para que lo busque (registro, largo, brillo, ancho, en qué
  16avos cae). Una idea de patrón o de movimiento sí; terminar el track por él, no.
- **Con `.als`, entregá el mapeo en Ableton.** Con `.\arreglo.cmd insertar` (formato en `docs/formato-insertar.md`), una copia del `.als` con una pista por
  elemento que falta (`FALTA · <elemento>`) y un clip marcador de silencio en cada lugar donde va, con el nombre
  diciendo qué hace ahí. Ideas de synth o de ritmo: pista MIDI sin instrumento con las notas. Él busca los samples
  y los pone sobre los marcadores.
- **Curva de energía.** Antes de proponer, contá los escalones de energía (bloque `curvas`,
  `"modelo_energia": "estimada"`) de la referencia, de hoy y de la propuesta: que la propuesta no sume
  escalones sin querer. Lo que cambia de pistas que ya existen va en el mapeo como `IDEA ·` (MIDI) o
  `MARCA ·` (marcadores).
- **Parte por parte.** Si pide un tramo (ej. 33–113), trabajá ese tramo en profundidad y dejá el resto para después.

## 6. Formato de la respuesta
1. **En una línea**: qué es lo más importante que le falta al track.
2. **Mapa comparado**: tabla `Sección | Referencia (compases) | Tu track (compases) | Diferencia clave`.
3. **Diagnóstico por sección** (solo las que tienen algo para decir). Para cada una:
   - *Qué hay ahora* y *qué genera* (o qué no genera).
   - *Qué hace la referencia* en el mismo lugar y *qué genera*.
   - *Qué falta* (concepto del método).
4. **Las 3–5 movidas prioritarias**, numeradas, cada una con:
   **dónde** (sección + compás + tiempo) · **movida** (2–3 opciones de sonido, es un sandbox) ·
   **qué va a generar** · **referencia** (compás de la referencia donde se ve lo mismo).
5. **Para confirmar escuchando**: 2–4 preguntas cortas con compás y tiempo exactos.
6. Link al `comparacion.html` para que lo vea (línea de tiempo visual, con alineación por secciones).

Ejemplo de movida bien escrita:
> **2. HD1, compás 65 (1:58), inicio de la 2ª frase** — Hoy la 2ª frase repite la 1ª (sin cambios en ninguna banda).
> **Movida:** sumá un lift "por encima": un vox rep de una sílaba del vocal, una SD perc en el hueco del P4 o un open
> hat más grande; ideal si ya sonó en el bass drop (foreshadowing). **Genera:** sensación de progreso: el drop
> avanza aunque el hook sea el mismo. **Referencia:** London's On Fire c. 65 — vuelven el vox rep y la SD perc del bass drop.

## 7. Después
- Ofrecé guardar el diagnóstico en `analisis/<track>/diagnostico.md` (con fecha) para seguir el progreso.
- Cuando el productor traiga una versión nueva: `comparar <v2> <referencia>` y también `comparar <v2> <v1>`, y decí qué
  movidas ya están resueltas y cuáles siguen pendientes.
