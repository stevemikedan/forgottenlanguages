#!/bin/bash
set -e

echo "=== STONEBREAKER Setup ==="
echo ""

# 1. Start infrastructure
echo "[1/5] Starting PostgreSQL + Redis via Docker..."
docker compose up -d
echo "Waiting for services to be healthy..."
sleep 5

# 2. Backend setup
echo "[2/5] Setting up Python backend..."
cd backend
python -m venv .venv
source .venv/Scripts/activate 2>/dev/null || source .venv/bin/activate
pip install -r requirements.txt

# 3. Database migrations
echo "[3/5] Running database migrations..."
cd app
alembic revision --autogenerate -m "initial schema" 2>/dev/null || true
alembic upgrade head
cd ..

# 4. Seed data
echo "[4/5] Loading seed data..."
python -m seeds.seed_data

# 5. Frontend setup
echo "[5/5] Setting up frontend..."
cd ../frontend
npm install

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To start the application:"
echo "  Terminal 1 (backend):  cd backend && source .venv/Scripts/activate && python run.py"
echo "  Terminal 2 (frontend): cd frontend && npm run dev"
echo ""
echo "Then open http://localhost:5173"
