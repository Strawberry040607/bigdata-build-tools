@echo off
echo ========================================
echo  Hadoop Cluster Deployer - Startup
echo ========================================
echo.

:: Start backend
echo Starting backend server...
start "Backend" cmd /k "cd backend && python -m venv venv 2>nul && venv\Scripts\activate && pip install -r requirements.txt && python run.py"

:: Wait for backend to start
timeout /t 5 /nobreak > nul

:: Start frontend
echo Starting frontend server...
start "Frontend" cmd /k "cd frontend && npm install && npm run dev"

echo.
echo ========================================
echo  Services starting...
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:3000
echo  API Docs: http://localhost:8000/docs
echo ========================================
echo.
pause
