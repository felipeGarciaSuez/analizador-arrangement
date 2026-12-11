# Analizador de arrangement

Un coach de arrangement para productores de música electrónica. Compara tu track con un track terminado de
referencia y te explica, compás por compás, **qué le falta a la estructura**, **qué genera cada elemento** cuando
entra y cuando sale, y **qué hacer en qué compás** para que las subidas, los drops y los cambios peguen.

Está pensado para house y tech house (sirve para géneros de club en 4/4) y para usarse con **Claude Code**: vos le
hablás, Claude corre el análisis, lee los reportes y te devuelve un diagnóstico con movidas concretas. Si usás
Ableton, también lee tu proyecto `.als` y te deja el mapeo de la propuesta en una copia del proyecto.

## Qué podés hacer

- **Diagnosticar tu track contra una referencia**: fórmula (qué secciones faltan o sobran), contraste break/drop,
  builds (roll, riser, PIPO), lifts en la segunda frase, momentos en los compases 4 y 8 de cada frase.
- **Leer tu proyecto de Ableton**: qué pistas entran y salen en cada compás, automatizaciones, redobles.
- **Ver la propuesta en un mapa**: hoy vs propuesta compás por compás, curva de energía y grilla de 16avos.
- **Llevar la propuesta a Ableton**: una copia de tu `.als` con marcadores donde va cada elemento que falta.
- **Armar tu biblioteca de referencias**, con separación en stems (batería, bajo, voz, otros) y desgloses.
- **Seguir tu progreso** comparando cada versión nueva con la anterior.

La guía completa, con ejemplos de qué pedirle a Claude: **[docs/guia-de-uso.md](docs/guia-de-uso.md)**.

## Instalación (Windows)

Necesitás [Git](https://git-scm.com/download/win) y [Claude Code](https://claude.com/claude-code). El repo es
privado: primero aceptá la invitación que te llega por mail de GitHub.

1. **Bajá el repo** (en PowerShell, en la carpeta donde lo quieras):
   ```bash
   git clone https://github.com/felipeGarciaSuez/analizador-arrangement.git
   ```
2. **Abrí Claude Code en la carpeta `analizador-arrangement` y decile *"arranquemos"*.** Claude revisa qué falta y
   lo instala, corre la prueba, te hace unas preguntas para conocerte (quedan en tu `CLAUDE.local.md`) y te ayuda a
   sumar tu primera referencia. Si ya usás el analizador en otra compu, decíselo: te dice qué copiar de allá.

### A mano (lo mismo que hace Claude)

1. **Instalá la herramienta**: entrá a la carpeta `analizador-arrangement` y hacé doble clic en `instalar.cmd`
   (o corrélo desde la terminal). Si no tenés Python, te dice cómo instalar `uv`, que lo baja solo:
   ```bash
   winget install --id astral-sh.uv -e
   ```
2. **Opcional — ffmpeg**, para leer MP3, AIFF, FLAC o WAV que no sean estéreo a 44,1 kHz:
   ```bash
   winget install --id Gyan.FFmpeg -e
   ```
3. **Opcional — stems**: `instalar-stems.cmd` (baja ~1 GB). Separar un tema en CPU tarda ~0,6 veces lo que dura.
4. **Probá que todo ande**:
   ```bash
   .\.venv\Scripts\python.exe pruebas\verificar.py
   ```
   Tiene que terminar en **Todo OK**.

## Primer uso

Abrí Claude Code en la carpeta del repo y pedile, por ejemplo:

- *"Compará mi track `C:\bounces\mi track v3.wav` con `C:\refs\Artista - Tema.wav`. Siento que el drop no pega."*
- *"Acá está el proyecto: `C:\...\mi track.als`. ¿Qué le falta a la subida antes del segundo drop?"*
- *"Agregá esta referencia con stems: `C:\refs\Artista - Tema.wav`."*
- *"Desglosá este track como el video de Max Styler y guardalo como referencia."*

Exportá tu track **desde el compás 1** (sin silencio adelante). Si ponés locators en cada sección del `.als`, el
análisis usa tus secciones exactas.

**Que Claude te conozca**: copiá `CLAUDE.local.ejemplo.md` como `CLAUDE.local.md` y completalo (tu nombre, tu
género, tu jerga, cómo te gustan las recomendaciones). Queda solo en tu compu.

## Sin Claude

Los comandos también se corren a mano y dejan reportes en Markdown y HTML:

```bash
.\arreglo.cmd comparar "C:\bounces\mi track.wav" "C:\refs\Artista - Tema.wav"
```

Todos los comandos y sus opciones: [docs/comandos.md](docs/comandos.md).

## Dónde queda cada cosa

| Carpeta | Qué hay | ¿Se sube al repo? |
|---|---|---|
| `analisis/` | Tus análisis, comparaciones, stems y mapas | No |
| `referencias/` | Tu biblioteca de referencias | No (solo su README) |
| `CLAUDE.local.md` | Tus preferencias | No |
| `arreglo/` | El código del analizador | Sí |
| `conocimiento/` | El método y cómo leer el analizador (lo usa Claude) | Sí |
| `.claude/skills/` | Los flujos de Claude: analizar y desglosar referencias | Sí |
| `docs/`, `ejemplos/` | Guías, formatos y ejemplos | Sí |
| `pruebas/` | Tracks sintéticos con estructura conocida y la prueba automática | Sí |

## Actualizar

```bash
git pull
.\instalar.cmd
```

## Proponer cambios

¿Encontraste un error o tenés una idea? Abrí un **issue**. ¿Querés cambiar algo vos (o con Claude)? Abrí un **pull
request**: el circuito y las reglas están en [CONTRIBUTING.md](CONTRIBUTING.md). Cada PR corre la prueba automática.

## El método

Sale del desglose de **ZERMELO** de *"London's On Fire"* (Chris Lorenzo, Max Styler, Audio Bullys): fórmula HD2,
groove vs hooks, historias CLT (chill / lift / transition), punks P1–P8, triggers y chokes, rep / roll / rise / grow +
PIPO, las 4 B del main break. Está en `conocimiento/`, con complementos propios marcados **[+]**.
