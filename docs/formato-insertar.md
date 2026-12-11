# Formato del spec de `arreglo insertar`

`insertar` escribe una **copia** de un proyecto de Ableton (`.als`) con pistas nuevas abajo de todo, antes de las
returns, sueltas (fuera de los grupos) y con salida al Main, aunque el proyecto tenga todas sus pistas agrupadas.
El proyecto original no se toca. Ejemplo: [`ejemplos/insertar.json`](../ejemplos/insertar.json).

```bash
.\arreglo.cmd insertar "C:\...\mi track.als" mapeo.json
```

```json
{
 "salida": "mi track + mapeo.als",
 "carpeta_samples": "Marcadores",
 "color": 13,
 "pistas": [
  {"nombre": "FALTA · percusión que contesta", "tipo": "audio",
   "clips": [{"en": "42.2", "hasta": "42.3", "nombre": "contesta al chop · beat 2"}]},
  {"nombre": "IDEA · synth que contesta", "tipo": "midi", "sin_dispositivos": true,
   "clips": [{"desde": "66.1", "hasta": "67.1", "nombre": "idea: 1& · 2e · 2a",
              "notas": [["66.1.3", 0.25, 58, 100], ["66.2.2", 0.25, 58, 100]]}]},
  {"nombre": "NUEVO · crash", "tipo": "audio", "fader_db": -6, "warp": "beats",
   "clips": [{"archivo": "C:\\samples\\crash.wav", "en": "33.1", "ganancia_db": -3, "nombre": "crash"}]},
  {"nombre": "NUEVO · synth respuesta", "tipo": "midi", "plantilla": "SYNTH", "plantilla_indice": 0,
   "clips": [{"desde": "65.1", "hasta": "73.1", "nombre": "respuesta", "notas": []}]}
 ]
}
```

## Campos generales

| Campo | Qué es |
|---|---|
| `salida` | Nombre del `.als` nuevo, en la misma carpeta que el original (no puede ser el mismo archivo). |
| `carpeta_samples` | Subcarpeta de `<proyecto>/Samples/` donde se copian los archivos (y el marcador de silencio). |
| `color` | Color de Ableton (número de la paleta) para pistas y clips nuevos. |

## Pistas

| Campo | Qué es |
|---|---|
| `nombre` | Nombre de la pista. Convención: `FALTA · <elemento>` (algo nuevo que hay que buscar), `IDEA · <pista>` (patrón propuesto para algo que ya existe), `MARCA · <tema>` (marcadores de qué mover o cortar), `NUEVO · <elemento>` (con el sample ya puesto). |
| `tipo` | `audio` o `midi`. |
| `sin_dispositivos` | MIDI sin instrumento: solo lleva las notas de la idea. |
| `plantilla`, `plantilla_indice` | MIDI que conserva el instrumento de una pista existente con ese nombre (si hay varias, cuál). Sin plantilla, se clona cualquier pista MIDI con clips y se le sacan los dispositivos. |
| `fader_db` | Volumen de la pista en dB. |
| `warp` | Modo de warp de los clips de audio (por defecto `beats`). |

## Clips

**Audio** — un clip **sin `archivo` es un marcador**: un clip de silencio que dura de `en` a `hasta` (o
`largo_beats`; por defecto 1 beat), con el `nombre` diciendo qué va ahí. Con `archivo` (ruta absoluta o relativa al
spec) carga ese sample, copiado a `Samples/<carpeta_samples>`; `ganancia_db` ajusta el clip.

**MIDI** — `desde` / `hasta` delimitan el clip; `notas` es una lista de `[posición, duración en beats, nota MIDI,
velocidad]`. En el nombrado de Ableton, A#2 = nota 58.

## Localizadores

Cuando el productor pide solo marcas en la regla (sin pistas nuevas), el spec lleva `localizadores` y puede no
llevar `pistas`:

```json
{
 "salida": "mi track + localizadores.als",
 "localizadores": [
  {"en": "24.1", "nombre": "DROP · entran 808, clap y hats"},
  {"en": "35.3", "nombre": "STOP batería en 3 y 4"}
 ]
}
```

Dos localizadores del spec en el mismo lugar se juntan en uno (`a · b`). Los que el proyecto ya tiene no se tocan:
si ya hay uno en esa posición, el del spec se saltea con un aviso. Nombres cortos: Live los muestra en la regla y
los corta si se pisan.

## Posiciones

- `"compás.beat.16avo"`, todo desde 1: `"42.2"` = compás 42, beat 2; `"66.1.3"` = compás 66, beat 1, tercer 16avo.
- O un **número sin comillas** con la fracción de compás: `33.75` = compás 33, beat 4. Ojo: entre comillas,
  `"33.75"` se lee como compás 33, beat 75.
