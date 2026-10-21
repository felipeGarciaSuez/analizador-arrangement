## Qué cambia

<!-- En una o dos líneas: qué hace este PR y por qué. Si arregla un issue: "Arregla #12". -->

## Tipo de cambio

- [ ] Arreglo de un error de la herramienta
- [ ] Mejora o comando nuevo
- [ ] Calibración (umbrales del análisis)
- [ ] Base de conocimiento o skills (método, diagnóstico, cómo recomienda Claude)
- [ ] Documentación

## Cómo lo probé

<!-- Comandos que corriste y qué tracks usaste (sin subir audio con derechos). -->

- [ ] `.venv\Scripts\python.exe pruebas\verificar.py` da **Todo OK** (también corre solo en el PR).
- [ ] Si cambia lo que mide el analizador: comparé `analisis.json` antes y después con al menos un track real y
      expliqué abajo qué cambió y por qué.
- [ ] Si es un cambio de velocidad o de lectura de audio: `analisis.json` y los reportes salen idénticos byte a byte.

## Checklist

- [ ] Si cambié umbrales o calibración, lo anoté con fecha en `conocimiento/05-lectura-del-analizador.md`.
- [ ] Si toqué una skill de `.claude/skills/`, la copié igual a `.agents/skills/`.
- [ ] Si cambié un comando o un formato, actualicé `docs/` (y `CLAUDE.md` si Claude lo tiene que saber).
- [ ] No subo audio, stems, proyectos `.als` ni referencias personales.
