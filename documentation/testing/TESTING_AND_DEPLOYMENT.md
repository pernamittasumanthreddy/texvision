# Testing & Deployment Guide

## 1. Local Development Setup
### Backend & ML Engine
```powershell
python -m venv .venv --system-site-packages
.\.venv\Scripts\pip.exe install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe scripts\prepare_public_dataset.py
.\.venv\Scripts\python.exe scripts\seed_demo_data.py
.\.venv\Scripts\python.exe scripts\train_all_models.py
.\.venv\Scripts\python.exe backend\manage.py runserver 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

## 2. Automated Verification Commands
- **Django System Check**: `.\.venv\Scripts\python.exe backend\manage.py check`
- **Python Linter**: `.\.venv\Scripts\ruff.exe check backend ml_engine scripts tests`
- **Backend & ML Tests**: `.\.venv\Scripts\pytest.exe -v`
- **Frontend Build**: `cd frontend && npm run build`
- **Frontend Tests**: `cd frontend && npm test`

## 3. Docker Production Deployment
```bash
docker compose up --build -d
```
Services started:
- `postgres` (PostgreSQL 16)
- `backend` (Django + DRF + PyTorch CPU inference on port `8000`)
- `frontend` (Vite production bundle served via Nginx reverse proxy on port `3000`)
