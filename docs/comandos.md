# Comandos

Todos se corren desde la carpeta del repo, en PowerShell o en la terminal de Claude Code:
`.\arreglo.cmd <comando> ...`. `.\arreglo.cmd <comando> --help` muestra las opciones.

Los nombres de salida usan un *slug* del nombre: `"Artista - Tema"` → `Artista_-_Tema`.

## `analizar` — un track

```bash
.\arreglo.cmd analizar "C:\bounces\mi track.wav" [--bpm 126] [--inicio 0.0] [--secciones secciones.txt] [--nombre "Mi track"] [--stems] [--salida carpeta]
```

| Opción | Para qué |
|---|---|
| `--bpm` | BPM exacto si la detección falla (admite decimales: `127.9`). |
| `--inicio` | Segundo exacto del 1 del compás 1. |
| `--secciones` | Archivo con las secciones a mano (formato abajo). |
| `--nombre` | Nombre del análisis (por defecto, el nombre del archivo). |
| `--stems` | Separa batería / bajo / voz / otros con demucs y suma la actividad de cada stem por compás. |
| `--salida` | Carpeta de salida (por defecto `analisis/<slug>/`). |

**Sale**: `analisis/<slug>/reporte.md`, `reporte.html`, `analisis.json` (y `stems/` con `--stems`).
**Tarda**: ~5–8 s por tema (más la separación de stems, si la pedís).

## `comparar` — tu track contra una referencia

```bash
.\arreglo.cmd comparar <mio> <referencia> [--bpm-mio ...] [--inicio-mio ...] [--secciones-mio ...] [--bpm-ref ...] [--inicio-ref ...] [--secciones-ref ...] [--stems] [--salida carpeta]
```

`<mio>` y `<referencia>` pueden ser un audio, un `analisis.json`, una carpeta de análisis o el nombre de una
referencia guardada (`"Artista - Tema"`). Si es audio, primero lo analiza y lo guarda en `analisis/<slug>/`.

**Sale**: `analisis/comparaciones/<mio>__vs__<ref>/comparacion.md`, `comparacion.html`, `comparacion.json`.
Con dos análisis ya guardados tarda menos de 1 s.

## `referencia` — sumar un track a tu biblioteca

```bash
.\arreglo.cmd referencia "C:\refs\Artista - Tema.wav" --nombre "Artista - Tema" [--bpm ...] [--inicio ...] [--secciones ...] [--stems]
```

Igual que `analizar`, pero guarda en `referencias/<slug>/`. Con `--stems` además analiza cada stem con la grilla de
la mezcla (`referencias/<slug>/stems_analisis/<stem>/`) y calcula `stems_analisis/patrones.json` (quién toca en cada
16avo), que usan los paneles de referencia de `mapa`. También acepta un `analisis.json` para guardarlo como referencia.

## `als` — leer un proyecto de Ableton

```bash
.\arreglo.cmd als "C:\...\mi track.als" [--salida carpeta]
```

**Sale**: `analisis/<slug>/als/als.md` (mapa de pistas por compás, qué entra y qué sale, automatizaciones,
redobles) y `als.json`. Asume 4/4; no cuenta clips desactivados ni take lanes. Tarda ~1 s.

## `stems` — solo separar stems

```bash
.\arreglo.cmd stems "C:\refs\tema.wav" [--nombre "Artista - Tema"]
```

Separa `drums`, `bass`, `vocals` y `other` en `analisis/<slug>/stems/`. Requiere `instalar-stems.cmd`. Si los stems
ya existen, `--stems` en los otros comandos los reutiliza; este comando los vuelve a separar.

## `mapa` — dibujar hoy vs propuesta

```bash
.\arreglo.cmd mapa analisis\mi_track\propuesta.json [--salida pagina.html]
```

Lee un archivo de propuesta ([formato-mapa.md](formato-mapa.md)) y escribe `propuesta.html` (para abrir en el
navegador) y `propuesta.artifact.html` (versión sin `<html>`, para publicarla como Artifact de Claude).
Ejemplo: `.\arreglo.cmd mapa ejemplos\mapa\propuesta.json`.

## `insertar` — llevar la propuesta a Ableton

```bash
.\arreglo.cmd insertar "C:\...\mi track.als" analisis\mi_track\mapeo.json
```

Escribe **otro** `.als` al lado del tuyo con pistas nuevas (marcadores de silencio, ideas MIDI o samples) y/o
localizadores en la regla, según el spec ([formato-insertar.md](formato-insertar.md)). Copia los archivos que use a `<proyecto>/Samples/<carpeta>`.
Nunca modifica el proyecto original. Ejemplo de spec: `ejemplos/insertar.json`.

## Archivo de secciones

Una línea por sección: `<compás|m:ss> <macro> [rol]`. Lo que va después de `#` es comentario.

- **Macros**: `intro`, `bass_drop`, `break_1`, `hd1`, `main_break`, `hd2`, `outro` (también `break_2`, `hd3`...).
- **Roles** (opcional): `break`, `bridge`, `basement`, `build`, `build_lento`, `build_rapido`, `pipo`, `drop`.
  Por defecto `hd*` = `drop` y el resto = `break`.

```text
1    intro
17   bass_drop
33   break_1     break
49   break_1     build
55   break_1     pipo
57   hd1         drop
```

Ejemplo completo: [`ejemplos/secciones_londons_on_fire.txt`](../ejemplos/secciones_londons_on_fire.txt).

## Prueba

```bash
.\.venv\Scripts\python.exe pruebas\verificar.py
```

Genera dos tracks sintéticos con arrangement conocido, los analiza y compara contra la verdad, dibuja el mapa de
ejemplo y revisa las skills. Tiene que terminar en **Todo OK**.
