# Tu biblioteca de referencias

Acá se guardan los tracks terminados que usás para comparar. Es **local**: cada uno arma la suya y no se sube al
repo (solo este archivo está versionado).

Para sumar una referencia:

```bash
.\arreglo.cmd referencia "C:\...\Artista - Tema (Extended Mix).wav" --nombre "Artista - Tema" --stems
```

Queda en `referencias/Artista_-_Tema/` (`analisis.json`, `reporte.md`, `reporte.html` y, con `--stems`,
`stems_analisis/` con cada stem y los patrones de 16avos). Después comparás contra ella por el nombre:

```bash
.\arreglo.cmd comparar "C:\...\mi track.wav" "Artista - Tema"
```

Con Claude: *"agregá esta referencia: C:\...\tema.wav"* o *"desglosá este track como el video de Max Styler"*.
