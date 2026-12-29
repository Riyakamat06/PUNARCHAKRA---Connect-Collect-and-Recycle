@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"
if not exist "Frontend\dist\index.html" (
  echo Building the screens, first time only...
  cd Frontend
  call npm install
  call npm run build
  cd ..
)
if "%SECRET_KEY%"=="" set SECRET_KEY=pickwise-demo-secret
cd Backend
start "" http://localhost:8000
python -m uvicorn app.serve:app --port 8000
pause
