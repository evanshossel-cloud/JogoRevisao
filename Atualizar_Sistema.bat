@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ====================================================================
echo   ATUALIZADOR SEGURO - SNIPER DE LACUNAS (CAMARA DOS DEPUTADOS)
echo   Baixa novas melhorias sem mexer nas estatisticas de Evans / Carla!
echo ====================================================================
echo.

where git >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [AVISO] O Git nao esta instalado neste computador.
    echo Para atualizar manualmente sem perder progresso, basta copiar os arquivos
    echo novos do projeto SEM substituir a subpasta "usuarios".
    echo.
    pause
    exit /b 1
)

git pull origin main
echo.
echo [OK] Sistema atualizado com sucesso! Seus dados na pasta "usuarios/" continuam intactos.
echo.
pause
