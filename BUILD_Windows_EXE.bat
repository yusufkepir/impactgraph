@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Please install Python before building.
  pause
  exit /b 1
)
py -m pip install -r requirements_impactgraph.txt pyinstaller
py -m PyInstaller --noconfirm --clean --windowed --onefile --name ImpactGraphPro --collect-all matplotlib --hidden-import=tkinter ImpactGraph_Pro_v02.py
if errorlevel 1 (
  echo EXE build failed; read error above.
  pause
  exit /b 1
)
echo Windows executable saved at dist\ImpactGraphPro.exe
pause
