# Formato del archivo de propuesta (`arreglo mapa`)

`mapa` lee un JSON que describe **qué suena hoy** (sacado del `.als` ya leído con `arreglo als`), **qué cambia** en la
propuesta y, opcionalmente, las **referencias** alineadas. Lo escribe Claude; esta página sirve para entenderlo,
retocarlo a mano o mejorar la herramienta. Ejemplo completo que corre: [`ejemplos/mapa/propuesta.json`](../ejemplos/mapa/propuesta.json).

```json
{
 "titulo_pagina": "Mi track 33–96",
 "titulo": "Del 33 al 96: ...",
 "subtitulo": "mi track · 126 BPM · ...",
 "intro": "Texto de arriba de todo.",
 "als": "analisis/mi_track/als/als.json",
 "modelo_energia": "estimada",
 "carriles": [ ... ],
 "zonas": [ ... ],
 "bloques": [ ... ]
}
```

| Campo | Qué es |
|---|---|
| `als` | Ruta (desde la raíz del repo) al `als.json` que escribe `arreglo als`. |
| `modelo_energia` | `"estimada"`: la curva de tu track se estima con lo que pesa cada rol en una mezcla de tech house (kick + bajo ≈ 90 %), en la misma escala que la energía real de las referencias. Sin este campo, la curva es la densidad de elementos. |

## Carriles

Un carril es una fila del mapa. Se definen una vez y se usan en todas las zonas.

```json
{"id": "kick", "nombre": "KICK", "rol": "kick", "pistas": ["KICK"], "grupo_hp": true}
{"id": "hats", "nombre": "HATS loop 01", "rol": "bateria", "pistas": ["TOP LOOP"], "clip_contiene": "Hat Loop 01"}
{"id": "hp", "nombre": "HP del grupo", "rol": "auto", "automatizacion": {"pista": "DRUMS", "parametro": "Device On", "etiqueta": "HP"}}
{"id": "n_crash", "nombre": "FALTA · crash", "rol": "nuevo", "solo_propuesta": true}
```

| Campo | Qué es |
|---|---|
| `id` | Identificador para referirse al carril en los `cambios`. |
| `nombre` | Lo que se lee en el mapa. |
| `rol` | Color y peso en la energía: `kick`, `bajo`, `bateria`, `voz`, `hook`, `fx`, `auto` (automatización), `nuevo` (lo que falta). |
| `pistas` | Nombres de pistas del `.als` que forman el carril (suena si suena alguna). `"VOCAL#2"` = la segunda pista llamada VOCAL. |
| `clip_contiene` | Solo los clips cuyo nombre contiene este texto (pistas con varios loops distintos). |
| `automatizacion` | En vez de pistas: un parámetro on/off del `.als` (`pista`, `parametro`, `etiqueta`). |
| `grupo_hp` | `true` si el HP del grupo le afecta (kick, bajos): con el HP puesto pesa menos en la energía. |
| `solo_propuesta` | No existe hoy: solo aparece en la propuesta (los `FALTA ·`). |
| `peso`, `hp_factor` | Opcionales: pisan cuánto pesa el carril en la energía estimada y cuánto queda con el HP. |

## Zonas

Una zona es un tramo de compases con sus mapas (referencias, hoy, propuesta) y sus tarjetas.

```json
{
 "id": "z1", "titulo": "...", "intro": "...", "desde": 33, "hasta": 96,
 "referencias": [{"slug": "Artista_-_Tema", "offset": 16, "titulo": "Artista - Tema", "subtitulo": "su 17 = tu 33",
                  "secciones": [[33, 48, "Bass drop"], [49, 64, "Break 1"]]}],
 "secciones_hoy": [[33, 48, "Bass drop"], [49, 64, "Break"]],
 "secciones_propuesta": [[33, 48, "Bass drop"], [49, 64, "Break sin kick"]],
 "cambios": [
  {"carril": "kick", "desde": 49, "hasta": 64, "estado": "off", "nota": 1},
  {"carril": "n_crash", "desde": 49, "hasta": 49, "estado": "new", "etiqueta": "fuerte", "nota": 2},
  {"carril": "hp", "desde": 61, "hasta": 64, "estado": "new", "etiqueta": "HP abre", "hp": 0.5}
 ],
 "notas": [
  {"n": 1, "titulo": "...", "donde": "Break · 49–64", "cambia": "...", "porque": "...", "genera": "...", "ref": "..."}
 ]
}
```

| Campo | Qué es |
|---|---|
| `desde`, `hasta` | Compases de tu track (inclusive). |
| `referencias` | Opcional. `slug` de una referencia guardada **con stems** (`referencia --stems`); `offset` = cuántos compases restar a los tuyos para llegar a los de ella (`su compás = tu compás − offset`). Sus carriles salen de los stems y su curva es la energía real. |
| `secciones_*` | Etiquetas de secciones arriba de cada mapa: `[desde, hasta, "texto"]`. |
| `cambios` | Lo que cambia en la propuesta. `estado`: `new` (nuevo, rayado), `mod` (cambia el tratamiento, borde de color), `on` (suena), `off` (sale: si hoy sonaba se ve punteado). `etiqueta` = texto en la celda; `nota` = número de tarjeta que lo explica; `hp` (0–1) = cuánto está puesto un HP parcial. |
| `notas` | Tarjetas numeradas: `titulo`, `donde`, `cambia` (qué cambia), `porque`, `genera` (qué genera en el oyente) y `ref` (dónde pasa lo mismo en la referencia). |

## Bloques

Secciones extra de la página. Con `"arriba": true` van antes de la primera zona.

### `curvas` — la energía superpuesta

```json
{"id": "curvas", "tipo": "curvas", "arriba": true, "zona": "z1", "titulo": "...", "intro": "...", "nota": "...",
 "recortar": {"Artista - Tema": 84}}
```

Superpone las curvas de una zona (referencias, hoy y propuesta) y cuenta los **escalones** de cada una (más de
~2 dB de un compás al siguiente). `recortar` corta la curva de una referencia en un compás (por ejemplo, cuando ella
ya entró en su main break y la tuya no).

### `grilla` — 16avo por 16avo

```json
{"id": "grilla", "tipo": "grilla", "titulo": "...", "intro": "...", "paneles": [
 {"desde": 41, "compases": 2, "titulo": "...", "subtitulo": "...", "nota": "...",
  "filas": [{"nombre": "KICK", "rol": "kick", "celdas": "x...x...x...x...x...x...x...x..."},
            {"nombre": "FALTA · perc", "rol": "nuevo", "celdas": "....................n...........", "detalle": "corta, seca"}]},
 {"ref": "Artista_-_Tema", "desde": 57, "compases": 4, "titulo": "...",
  "filas": [{"nombre": "VOZ", "rol": "voz", "fuente": "V"}, {"nombre": "BAJO", "rol": "bajo", "fuente": "B"}]}
]}
```

- Panel **a mano** (sin `ref`): `celdas` tiene 16 caracteres por compás. `x` golpe / suena, `#` sostenido fuerte,
  `o` o `-` suave, `n` nuevo (rayado), `s` sale (punteado), `.` nada.
- Panel **de una referencia** (`ref` = slug con stems): cada fila toma sus celdas de los stems con `fuente`:
  `K` kick, `M` clap / snare / percusión, `H` hats, `B` bajo, `O` synths y otros, `V` voz. `modo`: `ataques`
  (por defecto en K, M, H, B) o `actividad` (por defecto en O y V).

### `zoom` — beat a beat

```json
{"id": "zoom", "tipo": "zoom", "titulo": "...", "intro": "...", "desde": 31, "hasta": 33, "carriles": [
 {"nombre": "KICK", "rol": "kick", "eventos": [{"a": 31, "b": 32, "estado": "mod", "t": "con HP"},
                                               {"a": 32, "b": 33, "estado": "silencio", "t": "PIPO"}]}
]}
```

`a` y `b` son compases con decimales de beat (`32.5` = mitad del 32). `estado`: `on`, `mod`, `new`, `sale`,
`silencio`. `n` enlaza a la ficha de un elemento del bloque `sonidos`.

### `sonidos` — los elementos que faltan

```json
{"id": "elementos", "tipo": "sonidos", "titulo": "...", "items": [
 {"n": 1, "t": "Capa de 16avos", "donde": "49.1 → 64.3", "genera": "...", "buscar": "...", "pista": "FALTA · capa de 16avos"}
]}
```

Campos de cada ficha: `genera`, `buscar` (qué carácter tiene que tener), `como` (cómo armarlo), `pista` (en qué pista
del mapeo está), `archivo`, `libreria`, `cuidado`.

### Texto

Sin `tipo`: una lista de puntos.

```json
{"titulo": "Para confirmar escuchando", "intro": "...", "items": [{"t": "¿...?", "d": "Escuchá 1:58–2:00 ..."}]}
```
