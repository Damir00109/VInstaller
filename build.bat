@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [1/4] Зависимости сборки...
python -m pip install -r requirements.txt -q
if errorlevel 1 (
  echo Не удалось установить pyinstaller.
  pause
  exit /b 1
)

echo [2/4] Подготовка Tcl/Tk данных (Python 3.15 / Tcl 9)...
python prepare_tcl.py
if errorlevel 1 (
  echo Не удалось подготовить Tcl/Tk.
  pause
  exit /b 1
)

echo [3/4] Сборка VLauncherSetup.exe...
python -m PyInstaller --noconfirm --clean VLauncherSetup.spec
if errorlevel 1 (
  echo Сборка не удалась.
  pause
  exit /b 1
)

echo [4/4] Готово:
echo   dist\VLauncherSetup.exe
echo.
echo Если exe не открывается — поставьте Python 3.12/3.13 и соберите снова
echo (3.15 beta + PyInstaller пока капризны с tkinter).
pause
