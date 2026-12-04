# TexVision AI — System Architecture & Software Design

## 1. Abstract & Problem Statement
Manual fabric quality inspection in textile mills is slow, subjective, prone to inspector fatigue, and difficult to scale across high-speed weaving lines. **TexVision AI** automates textile surface inspection locally using deep learning and classical computer vision: classifying defects, localizing defective regions with bounding boxes and pixel masks, quantifying severity against configurable mill thresholds, and generating audit-ready PDF and CSV reports.

## 2. Existing System vs. Proposed System
| Aspect | Existing Manual Inspection | Proposed TexVision AI Platform |
|---|---|---|
| Throughput | Limited by human visual scan speed | Automated local inference in milliseconds per swatch |
| Consistency | Varies across shifts and operators | Deterministic thresholding and versioned CV models |
| Defect Localization | Rough chalk/sticker marking | Pixel-level segmentation masks + bounding-box coordinates |
| Traceability | Paper logs or manual spreadsheets | Normalized relational DB, JWT audit trails, PDF/CSV exports |
| Cost & Privacy | External cloud APIs risk proprietary patterns | 100% local PyTorch & OpenCV execution (zero paid APIs) |

## 3. High-Level System Architecture
```mermaid
flowchart LR
    UI["React 19 + TypeScript + Tailwind UI"] -->|HTTPS / JWT REST| API["Django 6 + DRF API Layer"]
    API -->|ORM| DB[("SQLite Dev / PostgreSQL Prod")]
    API -->|Local Files| MEDIA[("Media Storage: Original, Annotated, Masks, Reports")]
    API -->|"Inference & Training"| ML["Local PyTorch & OpenCV Engine"]
    ML --> CLS["Classification: CNN / ResNet50 / EfficientNet-B0"]
    ML --> DET["Detection & Localization: TinyYOLO / Gabor-FFT"]
    ML --> SEG["Segmentation: U-Net"]
    ML --> SEV["Configurable Severity & PASS/WARNING/FAIL Engine"]
```

## 4. Data Flow Diagram (Level 1)
```mermaid
flowchart TD
    Inspector["Quality Inspector / Admin"] -->|Upload Fabric Swatch| API["Inspection & Detection API"]
    API -->|Validate Format & Size| Preproc["OpenCV CLAHE & Normalization"]
    Preproc -->|Cached Model Tensor| Classifier["Active PyTorch Classifier"]
    Classifier -->|Category + Confidence| Localizer["U-Net / TinyYOLO / Gabor-FFT Localizer"]
    Localizer -->|Bounding Boxes + Area %| Severity["Severity Assessment Engine"]
    Severity -->|Configured Thresholds| Decision["PASS / WARNING / FAIL + Explanation"]
    Decision -->|Save Records & Annotated Image| DB[("Database + Media Store")]
    DB -->|Query History & Aggregates| Analytics["Dashboard, Analytics & PDF/CSV Reports"]
```

## 5. Entity-Relationship (ER) Diagram
```mermaid
erDiagram
    UserRole ||--o{ User : "assigned to"
    User ||--o{ UserActivity : "performs"
    User ||--o{ Inspection : "conducts"
    User ||--o{ FabricDataset : "creates"
    User ||--o{ InspectionReport : "generates"
    DefectCategory ||--o{ DatasetImage : "labels"
    DefectCategory ||--o{ Inspection : "classified as"
    DefectCategory ||--o{ DefectDetection : "typed by"
    FabricDataset ||--o{ DatasetImage : "contains"
    FabricDataset ||--o{ ModelVersion : "trains"
    ModelVersion ||--o{ TrainingExperiment : "tracked by"
    ModelVersion ||--o{ Inspection : "evaluated with"
    Inspection ||--o{ DefectDetection : "localizes"
    Inspection ||--o{ InspectionReport : "documented in"
```

## 6. Use Case Summary
- **Administrator**: Manage users & RBAC roles, configure defect categories and severity thresholds, ingest/split datasets, train/evaluate/activate ML models, inspect images, generate reports.
- **Quality Inspector**: Upload fabric images, view side-by-side/slider defect localization, review severity explanations, filter inspection history, export PDF/CSV reports.
- **Production Manager**: Monitor production quality KPIs, defect trends, pass/fail ratios, configure severity thresholds, export batch quality summaries.
