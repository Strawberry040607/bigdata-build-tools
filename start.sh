#!/bin/bash

echo "========================================"
echo " Hadoop Cluster Deployer - Startup"
echo "========================================"
echo

# Start backend
echo "Starting backend server..."
cd backend
python -m venv venv 2>/dev/null
source venv/bin/activate
pip install -r requirements.txt
python run.py &
BACKEND_PID=$!
cd ..

# Wait for backend to start
sleep 3

# Start frontend
echo "Starting frontend server..."
cd frontend
npm install
npm run dev &
FRONTEND_PID=$!
cd ..

echo
echo "========================================"
echo " Services started!"
echo " Backend:  http://localhost:8000 (PID: $BACKEND_PID)"
echo " Frontend: http://localhost:3000 (PID: $FRONTEND_PID)"
echo " API Docs: http://localhost:8000/docs"
echo "========================================"
echo
echo "Press Ctrl+C to stop all services"

# Wait for Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT
wait
