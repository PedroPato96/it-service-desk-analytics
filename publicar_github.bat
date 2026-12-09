@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Publicar no GitHub

echo ============================================
echo   Publicar projeto no GitHub
echo ============================================
echo.

where git >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Git nao encontrado. Instale em https://git-scm.com/download/win
    pause
    exit /b 1
)

rem --- Confere se o Git sabe quem voce e --------------------------------
for /f "delims=" %%i in ('git config user.name') do set "GITNAME=%%i"
if not defined GITNAME (
    set /p GITNAME=Seu nome para os commits: 
    call git config --global user.name "%%GITNAME%%"
)
for /f "delims=" %%i in ('git config user.email') do set "GITMAIL=%%i"
if not defined GITMAIL (
    set /p GITMAIL=Seu e-mail do GitHub: 
    call git config --global user.email "%%GITMAIL%%"
)

rem --- Roda os testes antes de publicar (se o ambiente ja existir) ------
if exist ".venv\Scripts\python.exe" (
    echo Rodando os testes ...
    ".venv\Scripts\python.exe" -m pytest -q
    if errorlevel 1 (
        echo.
        echo [ATENCAO] Algum teste falhou. Publicacao cancelada.
        pause
        exit /b 1
    )
    echo.
)

rem --- Mostra o que vai subir ------------------------------------------
git status --short
echo.

set "MSG="
set /p MSG=Mensagem do commit (Enter = "Atualiza projeto IT Service Desk Analytics"): 
if not defined MSG set "MSG=Atualiza projeto IT Service Desk Analytics"

git add -A
git commit -m "%MSG%"
if errorlevel 1 echo (Nada novo para commitar, seguindo para o push.)

git branch -M main
git push -u origin main
if errorlevel 1 (
    echo.
    echo [ERRO] O push falhou.
    echo - Se pedir login, entre com sua conta do GitHub na janela que abrir.
    echo - Se o GitHub ja tiver arquivos (ex.: README criado pelo site), rode:
    echo     git pull --rebase origin main
    echo   e depois execute este arquivo de novo.
    pause
    exit /b 1
)

echo.
echo Pronto! Veja em: https://github.com/PedroPato96/it-service-desk-analytics
start "" "https://github.com/PedroPato96/it-service-desk-analytics"
pause
