export type UserRoleCode = "ADMIN" | "QUALITY_INSPECTOR" | "PRODUCTION_MANAGER";

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  full_name: string;
  first_name?: string;
  last_name?: string;
  role: number | null;
  role_code: UserRoleCode;
  role_name: string;
  department: string;
  employee_id: string;
  phone: string;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
  created_at: string;
}

export interface DefectCategory {
  id: number;
  name: string;
  slug: string;
  description: string;
  color_hex: string;
  severity_weight: number;
  is_defect_free: boolean;
  is_active: boolean;
}

export interface DefectDetectionBox {
  id: number;
  label: string;
  category_name: string;
  color_hex: string;
  confidence: number;
  bbox_x: number;
  bbox_y: number;
  bbox_width: number;
  bbox_height: number;
  area_px: number;
  area_percentage: number;
  severity_contribution: number;
}

export interface InspectionItem {
  id: number;
  inspection_code: string;
  inspector_username: string;
  batch_id: string;
  fabric_type: string;
  loom_id: string;
  original_image_url: string | null;
  annotated_image_url: string | null;
  mask_image_url?: string | null;
  image_width: number;
  image_height: number;
  processing_status: "PENDING" | "PROCESSING" | "COMPLETED" | "FAILED";
  predicted_category: number | null;
  predicted_category_name: string;
  predicted_category_color: string;
  confidence_score: number;
  alternative_predictions?: { category: string; confidence: number }[];
  defect_count: number;
  total_defect_area_px?: number;
  defect_area_percentage: number;
  severity_level: "NONE" | "LOW" | "MEDIUM" | "HIGH";
  severity_score: number;
  quality_status: "PASS" | "WARNING" | "FAIL" | "PENDING";
  status_explanation?: string;
  model_version?: number | null;
  model_version_name: string;
  model_architecture?: string;
  inference_time_ms: number;
  notes?: string;
  detections?: DefectDetectionBox[];
  created_at: string;
  updated_at?: string;
}

export interface SeverityThresholdConfig {
  id: number;
  name: string;
  low_max_area_pct: number;
  medium_max_area_pct: number;
  low_max_defects: number;
  medium_max_defects: number;
  pass_max_severity_score: number;
  warning_max_severity_score: number;
  min_confidence_threshold: number;
  is_active: boolean;
  updated_by_username: string;
  updated_at: string;
}

export interface DashboardAnalytics {
  summary: {
    total_inspections: number;
    defective_images: number;
    defect_free_images: number;
    pending_images: number;
    defect_detection_rate_pct: number;
    pass_count: number;
    warning_count: number;
    fail_count: number;
    pass_rate_pct: number;
    avg_inference_ms: number;
    avg_confidence_pct: number;
    avg_defect_area_pct: number;
  };
  category_distribution: {
    name: string;
    count: number;
    color: string;
    is_defect_free: boolean;
  }[];
  severity_distribution: {
    severity: string;
    count: number;
  }[];
  daily_trends: {
    date: string;
    total: number;
    defective: number;
    defect_free: number;
    pass_count: number;
    warning_count: number;
    fail_count: number;
  }[];
  recent_inspections: InspectionItem[];
  active_model: {
    id: number;
    name: string;
    architecture: string;
    version_tag: string;
    accuracy: number | null;
    f1_score: number | null;
  } | null;
}

export interface FabricDatasetItem {
  id: number;
  name: string;
  version: string;
  source_type: string;
  description: string;
  license_info: string;
  root_path: string;
  total_images: number;
  valid_images: number;
  duplicate_images: number;
  train_count: number;
  val_count: number;
  test_count: number;
  class_distribution: Record<string, number>;
  preprocessing_config: Record<string, unknown>;
  status: string;
  created_by_username: string;
  created_at: string;
  sample_images?: DatasetImageRow[];
}

export interface DatasetImageRow {
  id: number;
  filename: string;
  original_width: number;
  original_height: number;
  file_size_bytes: number;
  is_duplicate: boolean;
  category_name: string;
  split: string;
  has_mask: boolean;
  is_valid: boolean;
  validation_notes: string;
}

export interface ModelVersionItem {
  id: number;
  name: string;
  architecture: "CNN" | "RESNET50" | "EFFICIENTNET_B0" | "YOLO" | "UNET";
  version_tag: string;
  dataset: number | null;
  dataset_name: string;
  dataset_version: string;
  num_classes: number;
  class_names: string[];
  input_size: number;
  accuracy: number | null;
  precision: number | null;
  recall: number | null;
  f1_score: number | null;
  roc_auc: number | null;
  map_50: number | null;
  iou_score: number | null;
  avg_inference_ms: number | null;
  confusion_matrix: number[][];
  is_active: boolean;
  status: string;
  notes: string;
  created_by_username: string;
  created_at: string;
}

export interface TrainingExperimentItem {
  id: number;
  model_version: number;
  model_name: string;
  architecture: string;
  version_tag: string;
  dataset_name: string;
  epochs: number;
  batch_size: number;
  learning_rate: number;
  optimizer: string;
  random_seed: number;
  train_loss_history: number[];
  val_loss_history: number[];
  train_acc_history: number[];
  val_acc_history: number[];
  duration_seconds: number | null;
  status: string;
  error_message: string;
  started_at: string;
  completed_at: string | null;
}

export interface InspectionReportItem {
  id: number;
  report_code: string;
  title: string;
  report_format: "PDF" | "CSV";
  scope: "SINGLE" | "BATCH";
  inspection: number | null;
  inspection_code: string;
  download_url: string;
  summary_stats: Record<string, number>;
  generated_by_username: string;
  created_at: string;
}

export interface UserActivityItem {
  id: number;
  user: number | null;
  username: string;
  user_full_name: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
