---
name: desglosar-referencia
description: Arma el desglose completo de un track de referencia al estilo ZERMELO (qué entra, qué sale, por qué y qué genera, compás a compás) y lo guarda en referencias/ para usarlo en comparaciones futuras. Usar cuando el productor diga "desglosá este track", "agregá esta referencia", "analizá este tema como el video de Max Styler" o quiera sumar un track terminado a su biblioteca de referencias.
---

# Desglosar una referencia (estilo ZERMELO)

El resultado es un archivo como `conocimiento/02-referencia-londons-on-fire.md`, pero para el track nuevo,
guardado en `referencias/<slug>/desglose.md`, más el análisis de la herramienta en la misma carpeta.

## 1. Analizar
```
.\arreglo.cmd referencia "<audio>" --nombre "Artista - Tema" --stems
```
(`--stems` si demucs está instalado: da cuándo entra/sale batería, bajo, voz y otros, y deja en
`referencias/<slug>/stems_analisis/` el análisis de cada stem con la grilla de la mezcla + `patrones.json` (lo que
usa `mapa` para los paneles de la referencia). Si no, sin `--stems`.)
Leé `referencias/<slug>/reporte.md`.

## 2. Confirmar la estructura con el productor
- Proponé la fórmula detectada con compases y tiempos. Pedí que confirme o corrija los bordes.
- Si hay que corregir, escribí `referencias/<slug>/secciones.txt` y re-analizá con `--secciones`.

## 3. Escucha guiada (lo que el audio no puede decir)
Armá una lista de 6–12 puntos de escucha **con tiempo exacto** priorizando: el compás 1 de cada sección, los P8
de los drops, el PIPO, el inicio del lift (2ª frase), los cambios del build. Para cada punto, una pregunta concreta:
> "2:13 (c. 73): ¿qué sonido nuevo pasa a ser protagonista? El hook armónico cambia (similitud 0,48)."
> "1:58 (c. 64→65): ¿qué entra en el 65? ¿Es algo que ya sonó antes en el track?"

Si el productor no tiene tiempo de escuchar, desglosá con lo que da el análisis y marcá lo no confirmado como *(por confirmar)*.

## 4. Escribir el desglose
Plantilla (copiá la estructura de `02-referencia-londons-on-fire.md`):
1. Encabezado: artista, tema, BPM, compases, duración, cómo se numeran los compases.
2. **Mapa general**: tabla `Compases | Tiempo | Sección | Rol en la fórmula`.
3. **Sección por sección**: tabla `Compás/posición | Entra / sale | Qué genera`. Incluí punks (P1/P2/P4/P6/P8),
   triggers, chokes, lifts, ingredientes del build y el PIPO.
4. **Relaciones**: contraste break/drop, HD2 vs HD1 (qué se mantiene / qué se eleva), main break vs break 1.
5. **Lecciones** (5–10): lo que este track enseña y se puede aplicar a otros.
Marcá con *(por confirmar)* todo lo que salga solo de métricas.

## 5. Cerrar
- Guardá `desglose.md` en `referencias/<slug>/` y decile al productor que ya puede usarla con
  `.\arreglo.cmd comparar <su track> "<slug>"`.
- Si el track enseña algo que no está en `01-teoria-arrangement.md`, proponé agregarlo como complemento **[+]**
  (sin tocar lo [Z]).
