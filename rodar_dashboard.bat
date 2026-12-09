@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title IT Service Desk Analytics

echo ============================================
echo   IT Service Desk Analytics - Dashboard
echo ============================================
echo.

rem --- Localiza o Python ---------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [ERRO] Python nao encontrado.
    echo Instale em https://www.python.org/downloads/ e marque "Add Python to PATH".
    pause
    exit /b 1
)

rem --- Cria o ambiente virtual na primeira vez -------------------------
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Criando ambiente virtual .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERRO] Nao foi possivel criar o ambiente virtual.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Ambiente virtual encontrado.
)

rem --- Instala / atualiza dependencias ---------------------------------
echo [2/3] Instalando dependencias (so demora na primeira vez) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [ERRO] Falha ao instalar as dependencias. Verifique sua internet.
    pause
    exit /b 1
)

rem --- Gera os dados se o CSV nao existir -------------------------------
if not exist "data\tickets.csv" (
    echo Gerando dados sinteticos ...
    ".venv\Scripts\python.exe" data\generate_data.py
)

rem --- Sobe o dashboard -------------------------------------------------
echo [3/3] Abrindo o dashboard em http://localhost:8501
echo Para encerrar, feche esta janela ou aperte Ctrl+C.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.headless false
pause
