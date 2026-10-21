# Cómo leer el analizador (métricas → conceptos del método)

El analizador (`arreglo`) escucha el audio por números: no "oye" un vocal o un stab, mide energía, ataques,
brillo y ancho por compás. Esta guía traduce cada salida a los conceptos de `01-teoria-arrangement.md` y dice
dónde puede equivocarse. **Regla de oro: un dato del analizador es una pista, no un veredicto.** Se confirma
escuchando (preguntándole al productor por un compás puntual), con el `.als` o con stems.

## 1. Grilla
- **BPM** y **compás 1** (segundo del primer "1"). Si no coinciden con el DAW, todo lo demás queda corrido:
  re-analizar con `--bpm` y/o `--inicio`. En exports de Ableton el compás 1 suele estar en 0,0 s.
- La grilla es 4/4 constante. Un compás truncado o un cambio de compás (como la cola de London's On Fire) corre
  todo lo posterior: usar `--secciones` y mirar con cuidado lo que viene después.

## 2. Carriles de la línea de tiempo (1 carácter = 1 compás)

| Carril | Qué mide | Concepto que ayuda a ver | Ojo con |
|---|---|---|---|
| `sección` | rol detectado | fórmula (intro, bass drop, break, build, PIPO, hook drop, outro) | la segmentación es automática: verificar bordes |
| `kick` | ataque en graves en cada beat; █ con sub completo, ▄ con high-pass | groove presente / "dar descanso" con HP | un kick muy filtrado puede leerse como "sin kick" |
| `bajo` | graves *entre* kicks (offbeat) | bass drop, breaks que mantienen el groove vivo | pads o toms graves pueden sumar; un bajo muy sidechain se ve menos |
| `tops` | ataques periódicos en agudos; █ = con semicorcheas | lift de 16avos, elevation del drop 2, hat lift en builds | risers de ruido pueden tapar los hats |
| `ganchos` | energía *armónica* 300 Hz–5 kHz | entrada de hooks/vocal/pads; showcase | no distingue vocal de synth o pad (para eso: stems) |
| `energía` / `graves` / `agudos` | nivel relativo al propio track | contraste break/drop, curva de energía | es relativo: compará formas, no valores absolutos entre tracks |
| `ancho` | estéreo (side/mid) | "se abre el espacio", grow | reverbs mono o risers mono no lo mueven |
| `tensión` | brillo + agudos + densidad de ataques + redobles | builds (rep/roll/rise) | se satura arriba: un build "plano en lo alto" igual es build |
| `eventos` | x corte · R redoble · K kick roll · ^ riser · ~ graves graduales · ! sub drop · \| cambio de groove · +/− entra/sale algo · < estéreo | PIPO, roll, rise, HP sweep, triggers | un `+` dice que entró energía, no qué sonido |
| `punks` | cuánto suma/saca cada compás respecto del cuerpo de su frase | P1/P2/P4/P6/P8, clusters, edits | mide "algo pasa", no "qué": confirmar escuchando |

## 3. Secciones y frases
- **Partes internas**: cada macro-sección tiene partes (p. ej. Break 1 = break + build + PIPO).
- **Frases de 8** desde el inicio de la sección. Para cada una:
  - `Punks P1…P8`: `█` momento fuerte, `▄` medio, `·` nada. Lo esperable en un drop bien arreglado:
    algo en **P8** (siempre), en **P4**, y a menudo P1 (entry), P2/P6 (splash).
  - `vs. frase anterior`: **lift** (suma), **anti-lift** (saca), **igual (sin lift)**, o **cambio**.
    Es la lectura directa de la historia **CLT**.
  - `Parte A/B` + `hook 0.xx`: similitud del contenido armónico con la 1ª frase. Debajo de ~0,55 → probable **B**.
    Es una estimación (sin stems el bajo y los pads la contaminan).
- **Build**: lista de ingredientes detectados.
  - *Roll*: confiable si el redoble se escucha claro (snare/clap/tom en primer plano).
  - *Rise*: subida sostenida de brillo (riser, LP abriéndose). Confiable.
  - *PIPO*: corte de ≥ 3 beats antes del drop. Confiable; un PIPO de 1–2 beats aparece como `corte` en eventos.
  - *Rep*: "probable" si el contenido armónico se vuelve muy repetitivo beat a beat. Indirecto: preguntar.
  - *Grow*: solo se infiere por ancho estéreo. Poco confiable: casi siempre hay que preguntar.
  - *Staging*: compases donde entra algo nuevo (ideal: cada 4).

## 4. Relaciones
- **Contraste de breaks** (dB de graves): cuánto bajan los graves al entrar al break y cuánto suben al volver
  el drop. Tech house típico: > 10–15 dB. Menos de 8 → el break no "da descanso" o el drop no "vuelve".
- **Hook drop 1 → 2**: `mismo juguete / parecido / hook distinto` + qué suma la 1ª frase del HD2
  (elevation) + si hay **front-loading** probable.
- **Bass drop vs HD1**: si el bass drop se guarda espacio (HD1 más lleno/abierto).
- **Main break vs break 1**: largo e ingredientes → ¿está elevado?

## 5. Hallazgos automáticos
Son reglas simples con prioridad (P1 = más grave). Sirven de punto de partida:
- Antes de presentarlos, **validá cada uno** contra la línea de tiempo y el contexto (subgénero, intención).
- Descartá los que no aplican (p. ej. "outro corto" en un radio edit; "sin B" en un drop de 16).
- Sumá lo que el analizador no puede ver (sonido, intención, groove) preguntando.

## 6. Con `.als` (Ableton) — la fuente más precisa para el track propio
- Mapa de pistas por compás (█ sonando, ▓ con automatización, R densidad alta de notas = redoble).
- Tabla **qué entra / qué sale por compás** con nombres reales de pistas → el nivel "elementos" exacto.
- Automatizaciones relevantes (filtros, volumen, sends, dry/wet, reverb/delay): HP/LP sweeps, throws, grow.
- Locators = secciones que marcó el productor. Si existen, usalos como `--secciones` para el análisis del audio.
- Roles por nombre de pista (kick, bajo, voz, fx...). Si el nombre no dice nada ("Coffee Leaf"), preguntá.

## 7. Con stems (`--stems`, demucs)
- Carriles batería / bajo / voz / otros con **entra/sale** por compás. Es lo más cercano a "qué elementos entran
  y salen" en un track de referencia (que no tiene `.als`).
- Separación imperfecta: sangrado entre stems y vocales sintéticas que caen en "otros". Se filtra lo que no se
  escucha dentro de la mezcla, pero confirmá los momentos clave.
- Tarda ~1 min por minuto de audio en CPU. Los stems se guardan y se reutilizan.

## 8. Calibración con tracks reales (historial)
- **2026-10-16 · compás 1 (downbeat).** Con *La La Land* el "1" caía un beat antes: el corte de kick en el beat 4
  antes de cada sección (un edit muy común) adelantaba el cambio. Ahora se combinan dos medidas de cambio: 2
  compases contra 2, salteando el beat previo, y 1 contra 1. Solo cuentan los picos, y si el primer sonido del
  track cae en ese "1" su puntaje se multiplica ×1,3. Verificado: La La Land 0,011 s, Oldskool Flavor 0,012 s y los
  dos sintéticos en 0.
- **2026-10-16 · `.als` on/off.** Las automatizaciones booleanas (por ejemplo, prender un AutoFilter) se leen como
  tramos encendidos (escalón), no como rampas.
- **Stems de referencia:** analizar cada stem con la misma grilla (`analizar stem.wav --bpm X --inicio Y`) da
  kick / hats / rolls / bajo / synth (nivel, ancho, brillo) / voz por compás. Se guardan en
  `referencias/<slug>/stems_analisis/`. Desde el 2026-10-21 `referencia --stems` lo hace solo, con la grilla de la
  mezcla, y calcula `patrones.json` en el mismo paso (mismo resultado que los 4 comandos por separado).

- **2026-10-16 · curva de energía (escalones).** En los stems de La La Land y Oldskool, kick + bajo son ~90 % de
  la energía medida: en los drops están en 0 dB todo el tiempo y la voz o el synth suben y bajan hasta 30 dB sin
  mover la mezcla más de 0,5 dB. Con el kick en HP y el bajo bajo, la mezcla cae 6–8 dB aunque la voz esté al
  frente. Sin `bounce`, la energía del track del productor se estima con ese peso (`"modelo_energia": "estimada"` en el
  spec de `mapa`; pesos en `arreglo/mapa.py`). Un **escalón** = más de 2 dB de un compás al siguiente. Del bass
  drop al main break: La La Land 4 escalones en 80 compases, Oldskool 5; un track en producción que se sentía "a los saltos", 8. Bloque
  `curvas` del mapa = las curvas superpuestas con su conteo.

- **2026-10-21 · grabaciones de sets.** Audio mono grabado de un set (un ID sin editar): el BPM hay que ajustarlo a la
  décima (127,9, no 128; con 128 la grilla se corre casi un 16avo para el compás 60). Para afinarlo, mirá en los
  patrones que el kick (banda M de batería) caiga en `x...` en el principio y en el final del tema. En estos audios
  demucs mete el bajo en la banda K de batería: el kick se lee del `groove` del stem de batería. El bajo, el synth y
  la voz se leen bien. Un warp de Ableton con dos marcadores pegados da un BPM redondo que no es
  el real.

## 9. Cómo validar rápido con el productor
Pedile que escuche **compases puntuales**, no secciones enteras:
> "Escuchá 1:58–2:00 (compás 64 → 65): ¿qué entra justo en el 65? El analizador ve +1,5 dB en medios."

Y pedí lo que el audio no da: nombre de los hooks, qué es cada sonido, qué intención tenía con cada parte.
