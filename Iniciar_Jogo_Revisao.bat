@echo off
chcp 65001 >nul
title Sniper de Lacunas - Camara dos Deputados (17/01/2027)
cd /d "%~dp0"

REM Verifica se o servidor ja esta rodando na porta 8765
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8765/api/dashboard' -UseBasicParsing -TimeoutSec 1; exit 0 } catch { exit 1 }"
if %ERRORLEVEL% EQU 0 (
    echo Servidor ja esta ativo! Abrindo o navegador...
    start "" "http://127.0.0.1:8765"
    exit /b 0
)

REM Testa se existe .venv valido neste computador; senao usa o Python instalado no Windows
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        ".venv\Scripts\python.exe" server.py
        goto :fim
    )
)

where python >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    python server.py
    goto :fim
)

where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    py -3 server.py
    goto :fim
)

echo.
echo [AVISO] O Python nao foi encontrado neste computador.
echo Para instalar rapidamente pelo Windows, abra o Prompt/PowerShell e rode:
echo     winget install Python.Python.3.12
echo Ou baixe em https://www.python.org/downloads/ (marque "Add Python to PATH").
echo.
:fim
pause
