# Machine Learning Pipeline & Dataset Methodology

## 1. Datasets Investigated & Used
### AITEX Fabric Image Database (Primary Active Dataset)
- **Source**: Universitat Politècnica de València / AITEX (`Defect_images`, `NODefect_images`, `Mask_images`).
- **Structure**: 4096×256 wide-strip textile scans across 7 fabric weaves with pixel-level ground-truth segmentation masks.
- **Patch Extraction (`scripts/prepare_public_dataset.py`)**: Wide strips are sliced into 256×256 square swatches aligned with ground-truth masks, producing 662 raw patches across Defect-Free Fabric, Broken Yarn, Missing Yarn, Weaving Irregularities, Surface Abnormalities, Thread Defects, Stains, Slubs, and Holes.
- **Deduplication & Splitting**: SHA-256 exact hashing and 64-bit perceptual difference hashing (`dHash`, Hamming distance ≤ 3) flag near-duplicate uniform swatches, followed by a deterministic 70% / 15% / 15% stratified split (`seed=42`). The `test` split is strictly held out and never seen during training or hyperparameter selection.

### TILDA & Generic Adapters (`ml_engine/datasets/adapters.py`)
- `AITEXAdapter`, `TILDAAdapter`, `GenericFolderAdapter` allow seamless import of external textile datasets with differing directory structures and naming conventions.

## 2. 15-Step Local Computer Vision Pipeline
1. Dataset ingestion & adapter normalization
2. Integrity validation & cryptographic/perceptual deduplication
3. LAB-space CLAHE contrast normalization & ImageNet standardization
4. Stratified train / validation / held-out test splitting
5. Training-only geometric & photometric augmentation (flips, ±15° rotation, subtle color jitter)
6. PyTorch model training (`AdamW` + cosine annealing)
7. Validation checkpoint selection (best validation accuracy / IoU / loss)
8. Unbiased held-out test evaluation (Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, mAP@0.50, IoU, Latency)
9. Model comparison & registration in `ModelVersion`
10. Checkpoint serialization (`ml_engine/checkpoints/*.pt`)
11. Thread-safe in-memory `ModelRegistry` caching in Django backend
12. Real-time local inference (`POST /api/detection/predict/`)
13. Pixel segmentation & Gabor-FFT anomaly localization + bounding-box rendering
14. Configurable severity & `PASS`/`WARNING`/`FAIL` explanation generation
15. ReportLab PDF & CSV report export

## 3. Measured Model Evaluation Results (AITEX Held-Out Test Split)
All models were trained strictly on the `train` (353 patches) and `val` (73 patches) splits and evaluated once on the held-out `test` split (75 patches) with `seed=42`:

| Model Architecture | Accuracy | Macro Precision | Macro Recall | Macro F1 | ROC-AUC | mAP@0.50 / IoU | Avg Inference |
|---|---|---|---|---|---|---|---|
| Baseline CNN (`CNN v1.0.0`) | 73.33% | 22.72% | 32.15% | 0.2629 | 0.8853 | — | 75.15 ms |
| EfficientNet-B0 (`EFFICIENTNET_B0 v1.0.0`, Active) | 81.33% | 57.14% | 53.05% | 0.5260 | 0.9237 | — | 26.89 ms |
| ResNet50 (`RESNET50 v1.0.0`) | 74.67% | 49.40% | 49.49% | 0.4574 | 0.9500 | — | 396.42 ms |
| TinyYOLO (`YOLO v1.0.0`) | — | — | — | — | — | mAP@0.50: 0.0000 | 25.84 ms |
| U-Net (`UNET v1.0.0`, 128×128) | — | — | — | — | — | IoU: 0.4292 | 183.76 ms |

> Full per-class precision, recall, confusion matrices, and training loss/accuracy curves are stored in the `ModelVersion` and `TrainingExperiment` database tables and displayed live under `/models`.

## 4. Limitations & Future Enhancements
- **Minority Class Scarcity**: Certain defect classes in AITEX (e.g., *Holes*, *Slubs*) contain very few raw instances, causing lower per-class recall compared to frequent classes (*Broken Yarn*, *Defect-Free Fabric*). Expanding training with focal loss, weighted sampling, or additional public fabric datasets (e.g., TILDA / FabricDefect) is recommended.
- **CPU Inference Latency**: On CPU-only hardware, deep backbones (ResNet50) run slower than EfficientNet-B0 or Baseline CNN; ONNX Runtime / GPU acceleration can further reduce per-swatch latency for high-speed loom camera streams.
- **Live Camera Streams**: Future iterations can add RTSP / GigE Vision line-scan camera ingestion via WebSockets for continuous roll inspection.
