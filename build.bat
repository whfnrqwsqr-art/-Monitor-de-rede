@echo off
REM Gera dist\MonitorRede\MonitorRede.exe e o instalador dist\MonitorRede-Setup-0.1.0.exe
REM Requisitos: Python 3.11+ (python.org) e Inno Setup 6 (jrsoftware.org)
setlocal
cd /d "%~dp0\.."

set "PY=py -3"
where py >nul 2>nul
if errorlevel 1 (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python nao encontrado. Instale o Python 3.12 em https://www.python.org/downloads/
    exit /b 1
  )
  set "PY=python"
)

if not exist .venv-build %PY% -m venv .venv-build
call .venv-build\Scripts\activate.bat || exit /b 1

python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || exit /b 1

pyinstaller --noconfirm --clean --onedir --noconsole ^
  --name MonitorRede ^
  --paths . ^
  --add-data "app\static;app\static" ^
  --collect-submodules uvicorn ^
  --collect-submodules websockets ^
  --hidden-import app.main ^
  windows\run_server.py || exit /b 1

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo.
  echo Executavel pronto em dist\MonitorRede\MonitorRede.exe
  echo Inno Setup 6 nao encontrado: instale em https://jrsoftware.org/isdl.php para gerar o instalador.
  exit /b 0
)

"%ISCC%" windows\installer.iss || exit /b 1
echo.
echo Instalador pronto em dist\MonitorRede-Setup-0.1.0.exe
