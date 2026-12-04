@echo off
cd /d "%~dp0"
if not exist app.py (
  echo No encuentro app.py. Pone este archivo dentro de la carpeta pedidos, junto a app.py.
  pause
  exit /b
)
netstat -ano | findstr ":8502 " | findstr "LISTENING" >nul
if %errorlevel%==0 (
  echo La app ya esta abierta. Abriendo el navegador...
  start "" http://localhost:8502
  timeout /t 3 >nul
  exit /b
)
set "PY=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%PY%" goto abrir
where py >nul 2>nul && (set "PY=py" & goto abrir)
set "PY=python"
:abrir
echo Abriendo la app de pedidos... (no cierres esta ventana mientras la uses)
"%PY%" -m streamlit run app.py --server.port 8502
pause
