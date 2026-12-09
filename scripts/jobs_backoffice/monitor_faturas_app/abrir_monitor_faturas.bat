@echo off
setlocal
title Monitor de Faturas - Serena
rem ---------------------------------------------------------------------------
rem Atualiza o repositorio (git pull) e abre o Monitor de Faturas.
rem Duplo clique, de qualquer pasta. Para ter na area de trabalho, crie um atalho
rem deste arquivo (botao direito > Enviar para > Area de trabalho).
rem
rem Se a atualizacao falhar (sem rede/VPN ou arquivo alterado a mao), o app abre
rem na versao que ja esta na pasta. O .bat usa so ASCII de proposito: o cmd do
rem Windows mostra acento errado.
rem ---------------------------------------------------------------------------

cd /d "%~dp0"
for %%I in ("%~dp0..\..\..") do set "RAIZ=%%~fI"
set "VENV=%RAIZ%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "ENV_FILE=%RAIZ%\scripts\jobs_backoffice\.env"
set "REQ=%~dp0requirements.txt"
set "REQ_OK=%VENV%\monitor_faturas.requirements.txt"
set "AVISO="

echo.
echo [1/3] Buscando atualizacoes do repositorio...
where git >nul 2>&1
if errorlevel 1 (
  echo Git nao encontrado neste computador. Abrindo a versao que ja esta na pasta.
  set "AVISO=1"
) else (
  git -C "%RAIZ%" pull --ff-only
  if errorlevel 1 (
    echo.
    echo Nao deu para atualizar: sem rede/VPN ou ha arquivo alterado a mao nesta pasta.
    echo Abrindo a versao que ja esta aqui.
    set "AVISO=1"
  )
)

echo.
echo [2/3] Conferindo o ambiente Python...
if not exist "%PY%" (
  echo Criando o ambiente Python. So acontece na primeira vez, pode demorar alguns minutos.
  where py >nul 2>&1
  if errorlevel 1 (
    python -m venv "%VENV%"
  ) else (
    py -3 -m venv "%VENV%"
  )
  if not exist "%PY%" (
    echo.
    echo Nao consegui criar o ambiente. O Python 3 esta instalado? Baixe em python.org
    echo e marque "Add python.exe to PATH" na instalacao.
    pause
    exit /b 1
  )
)

rem Instala as dependencias so na primeira vez e quando o requirements.txt mudar.
fc /b "%REQ%" "%REQ_OK%" >nul 2>&1
if errorlevel 1 (
  echo Instalando as dependencias do app...
  "%PY%" -m pip install -q --disable-pip-version-check -r "%REQ%"
  if errorlevel 1 (
    echo.
    echo A instalacao das dependencias falhou. Veja a mensagem acima.
    pause
    exit /b 1
  )
  copy /y "%REQ%" "%REQ_OK%" >nul
) else (
  echo Dependencias em dia.
)

if not exist "%ENV_FILE%" (
  echo.
  echo Falta o arquivo de configuracao do Snowflake:
  echo   %ENV_FILE%
  echo Peca o .env para quem mantem o app e salve nesse caminho.
  pause
  exit /b 1
)

rem Deixa a mensagem de falha da atualizacao legivel antes de a janela do app abrir.
if defined AVISO timeout /t 6 >nul

echo.
echo [3/3] Abrindo o Monitor de Faturas. O navegador pode abrir para o login do Snowflake.
"%PY%" main.py
if errorlevel 1 (
  echo.
  echo O app fechou com erro. Mande o texto acima para quem mantem o app.
  pause
)
endlocal
