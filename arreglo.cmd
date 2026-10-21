@echo off
rem Lanzador del analizador de arrangement. Uso: arreglo analizar track.wav
setlocal
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Falta instalar la herramienta: corre instalar.cmd ^(una sola vez^).
  exit /b 1
)
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
"%~dp0.venv\Scripts\python.exe" -X utf8 -m arreglo %*
