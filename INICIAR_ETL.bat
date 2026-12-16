@echo off
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>&1
if not errorlevel 1 (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        set "PY=py -3"
        goto iniciar
    )
)
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python 3 no esta instalado o no esta disponible en PATH.
    pause
    exit /b 1
)
set "PY=python"
:iniciar
start "PC 3 - Carga" cmd /k "%PY% carga.py"
start "PC 2 - Transformacion" cmd /k "%PY% transformacion.py"
start "PC 1 - Extraccion" cmd /k "%PY% extraccion.py"
exit /b
