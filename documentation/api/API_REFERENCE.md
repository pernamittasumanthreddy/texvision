# TexVision AI — REST API Reference

Interactive OpenAPI / Swagger documentation is served automatically at `/api/docs/` and schema JSON at `/api/schema/`.

## Authentication (`/api/auth/`)
- `POST /api/auth/register/` — Register a Quality Inspector or Production Manager account; returns JWT pair.
- `POST /api/auth/login/` — Authenticate via username or email; returns JWT `access` & `refresh` tokens.
- `POST /api/auth/logout/` — Blacklist refresh token and record logout audit event.
- `POST /api/auth/token/refresh/` — Rotate and refresh JWT access token.
- `GET / PATCH /api/auth/me/` — Read or update current authenticated user profile.
- `POST /api/auth/change-password/` — Verify current password and update to new password.

## AI Detection (`/api/detection/`)
- `POST /api/detection/predict/` — Multipart upload (`image`, `batch_id`, `fabric_type`, `loom_id`, `model_version_id`) executing local preprocessing, classification, localization, annotation rendering, and severity scoring.
- `GET /api/detection/results/{id}/` — Retrieve detailed detection output (by integer ID or `inspection_code`).
- `GET / POST / PATCH / DELETE /api/detection/categories/` — Manage active defect taxonomy (Admin write, authenticated read).

## Inspections & Thresholds (`/api/inspections/`)
- `GET / POST /api/inspections/` — Paginated inspection list with search and filters (`quality_status`, `severity_level`, `defect_type`, `date_from`, `date_to`, `batch_id`); `POST` creates & runs inference.
- `GET / DELETE /api/inspections/{id}/` — Retrieve full detail or delete an inspection record.
- `POST /api/inspections/{id}/reinspect/` — Re-run inference on an existing image using active or specified model version.
- `GET / PUT /api/inspections/severity-config/` — Read or update configurable severity & quality status thresholds.

## Analytics (`/api/analytics/`)
- `GET /api/analytics/dashboard/` — Summary KPIs, category distribution, severity breakdown, 30-day trend, active model, and recent inspections.
- `GET /api/analytics/defects/` — Per-category frequency, mean confidence, mean affected area %, and high-severity counts.
- `GET /api/analytics/trends/?days=30` — Daily and monthly pass/warning/fail volume and defect area trends.

## Datasets (`/api/datasets/`)
- `GET / POST /api/datasets/` — List datasets or create/ingest via ZIP upload or local directory path.
- `GET /api/datasets/{id}/` — Dataset metadata, split counts, class distribution, and sample image audit records.
- `POST /api/datasets/{id}/upload-images/` — Upload additional labeled images with automatic format validation and SHA-256/dHash duplicate detection.
- `POST /api/datasets/{id}/split/` — Run stratified train/val/test splitting.

## Models (`/api/models/`)
- `GET /api/models/` — List registered models.
- `GET /api/models/versions/` — List all model versions ordered by active status.
- `GET /api/models/evaluation/` — Side-by-side held-out test metrics comparison and training experiment history.
- `POST /api/models/train/` — Launch reproducible training & held-out evaluation (`CNN`, `RESNET50`, `EFFICIENTNET_B0`, `YOLO`, `UNET`).
- `POST /api/models/{id}/activate/` — Activate a trained model version for live inference.

## Reports (`/api/reports/`)
- `GET /api/reports/` — List generated PDF and CSV reports.
- `POST /api/reports/generate/` — Generate a `SINGLE` or `BATCH` report in `PDF` or `CSV` format.
- `GET /api/reports/{id}/download/` — Stream report file attachment.

## User Management (`/api/users/`)
- `GET / POST / PATCH /api/users/` — Admin user CRUD.
- `POST /api/users/{id}/assign-role/` — Assign RBAC role (`ADMIN`, `QUALITY_INSPECTOR`, `PRODUCTION_MANAGER`).
- `GET /api/users/roles/` — List available roles.
- `GET /api/users/activity/` — View user audit activity log.
