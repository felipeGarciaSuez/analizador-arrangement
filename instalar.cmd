@echo off
rem Instala el analizador: crea .venv con Python 3.12 y las dependencias (numpy + scipy).
rem Se corre una vez, con doble clic o desde la terminal. Correrlo de nuevo actualiza las dependencias.
setlocal
cd /d "%~dp0"
chcp 65001 >nul

echo.
echo === Analizador de arrangement: instalacion ===
echo.

where uv >nul 2>nul
if not errorlevel 1 goto :con_uv
where py >nul 2>nul
if not errorlevel 1 goto :con_py
goto :sin_python

:con_uv
echo [1/3] Creando el entorno con uv (si hace falta, baja Python 3.12 solo)...
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 .venv
  if errorlevel 1 goto :error
)
echo [2/3] Instalando numpy y scipy...
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if errorlevel 1 goto :error
goto :ffmpeg

:con_py
echo [1/3] Creando el entorno con Python 3.12 (py -3.12)...
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto :sin_python
)
echo [2/3] Instalando numpy y scipy...
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto :error
goto :ffmpeg

:ffmpeg
echo [3/3] Revisando ffmpeg...
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo   ffmpeg no esta instalado. Hace falta para leer MP3, AIFF, FLAC o WAV que no sean
  echo   estereo a 44,1 kHz. Los WAV estereo a 44,1 kHz funcionan sin ffmpeg.
  echo   Para instalarlo:  winget install --id Gyan.FFmpeg -e
  echo   y despues cerra y abri la terminal.
) else (
  echo   ffmpeg OK.
)
.venv\Scripts\python.exe -X utf8 -c "import numpy, scipy; print(f'\n  Listo: Python OK, numpy {numpy.__version__}, scipy {scipy.__version__}.')"
if errorlevel 1 goto :error
echo.
echo   Probalo con:   .\arreglo.cmd --help
echo   Para separar stems (bateria / bajo / voz / otros), corre ademas instalar-stems.cmd (~1 GB).
echo.
exit /b 0

:sin_python
echo.
echo   No encuentro Python 3.12 ni uv. La forma mas facil:
echo     winget install --id astral-sh.uv -e
echo   cerra y abri la terminal, y volve a correr instalar.cmd (uv baja Python solo).
echo   Alternativa: instalar Python 3.12 desde https://www.python.org/downloads/windows/
exit /b 1

:error
echo.
echo   Algo fallo en la instalacion (mira el mensaje de arriba). Si no se entiende, abri un issue en el repo
echo   con ese texto.
exit /b 1
