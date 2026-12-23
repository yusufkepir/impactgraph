@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.11 or 3.12 from python.org with PATH enabled.
  pause
  exit /b 1
)
py -m pip install -r requirements_impactgraph.txt
if errorlevel 1 (
  echo Could not install Python dependencies.
  pause
  exit /b 1
)
py ImpactGraph_Pro_v02.py
if errorlevel 1 pause
