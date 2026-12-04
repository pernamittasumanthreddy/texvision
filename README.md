# TexVision AI — AI-Powered Textile Defect Detection & Quality Inspection Platform

TexVision AI is a full-stack industrial computer vision platform for automated fabric defect detection, localization, pixel-level segmentation, configurable severity grading (`PASS` / `WARNING` / `FAIL`), and PDF/CSV quality inspection reporting. All machine learning training and inference run **100% locally** using PyTorch, Torchvision, and OpenCV—without paid APIs or fabricated metrics.

## Key Capabilities
- **Local Multi-Model CV Engine**: Trains and benchmarks Baseline CNN, ResNet50, EfficientNet-B0, TinyYOLO defect detector, and U-Net pixel segmenter on real textile imagery (AITEX Fabric Image Database).
- **Defect Localization & Comparison**: Generates bounding-box annotations, pixel segmentation overlays, affected area %, and an interactive Original vs. Annotated comparison slider.
- **Configurable Severity Assessment**: Computes explainable severity ratings (`NONE`, `LOW`, `MEDIUM`, `HIGH`) and quality dispositions (`PASS`, `WARNING`, `FAIL`) from customizable mill thresholds.
- **Dataset Administration**: Supports AITEX, TILDA, and generic folder adapters, image integrity validation, SHA-256 & perceptual dHash duplicate detection, and stratified 70/15/15 splitting.
- **Analytics & Reporting**: Real-time quality dashboard, defect frequency & longitudinal trends, and downloadable PDF (with embedded original & annotated swatches) and CSV reports.
- **RBAC Security**: JWT authentication with `ADMIN`, `QUALITY_INSPECTOR`, and `PRODUCTION_MANAGER` roles plus user activity audit logging.

## Architecture & Directory Layout
```text
TexVision-AI/
├── backend/                # Django 6 + DRF REST APIs (8 modular apps)
├── ml_engine/              # Local PyTorch & OpenCV pipelines, training, eval, inference
├── frontend/               # React 19 + TypeScript + Vite + Tailwind CSS + Recharts
├── scripts/                # AITEX dataset downloader/patcher, DB seeder, model trainer
├── tests/                  # Pytest unit & API integration tests
├── docker/                 # Backend & Nginx frontend Dockerfiles
├── documentation/          # Architecture, API reference, ML methodology, testing docs
└── docker-compose.yml
```

## Quick Start (Local Development)
1. **Python & Backend**:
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
2. **Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
3. **Demo Accounts** (seeded by `scripts/seed_demo_data.py`):
   - Administrator: `admin` / `Admin@12345`
   - Quality Inspector: `inspector` / `Inspector@12345`
   - Production Manager: `manager` / `Manager@12345`

## Documentation
- [System Architecture & Diagrams](documentation/architecture/SYSTEM_ARCHITECTURE.md)
- [REST API Reference](documentation/api/API_REFERENCE.md)
- [ML Pipeline & Dataset Methodology](documentation/research/ML_PIPELINE_AND_DATASET.md)
- [Testing & Deployment Guide](documentation/testing/TESTING_AND_DEPLOYMENT.md)
