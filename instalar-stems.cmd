@echo off
rem Instala demucs en .venv para separar stems (bateria / bajo / voz / otros). Opcional, ~1 GB (torch para CPU).
rem Antes hay que haber corrido instalar.cmd.
setlocal
cd /d "%~dp0"
chcp 65001 >nul

if not exist ".venv\Scripts\python.exe" (
  echo Primero corre instalar.cmd.
  exit /b 1
)
echo.
echo === Instalando demucs (separacion de stems). Baja ~1 GB, puede tardar unos minutos. ===
echo.
where uv >nul 2>nul
if not errorlevel 1 (
  uv pip install --python .venv\Scripts\python.exe -r requirements-stems.txt
) else (
  .venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements-stems.txt
)
if errorlevel 1 (
  echo.
  echo   Fallo la instalacion de demucs ^(mira el mensaje de arriba^).
  exit /b 1
)
.venv\Scripts\python.exe -X utf8 -c "import demucs, torch; print(f'\n  Listo: demucs {demucs.__version__}, torch {torch.__version__}.')"
if errorlevel 1 exit /b 1
echo   La primera separacion baja el modelo (~80 MB). En CPU tarda ~0,6 veces lo que dura el tema.
echo   Probalo con:   .\arreglo.cmd stems "un tema.wav"
echo.
exit /b 0
