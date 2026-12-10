/**
 * Maruti FabriScan - AI/ML/CV Engine Type Definitions
 * Specification: MSIL-FS-SRS-2026-V1.0
 */

export type DefectClassName =
  | "crazing"
  | "inclusion"
  | "patches"
  | "pitted_surface"
  | "rolled_in_scale"
  | "scratches";

export type SeverityLevel = "NONE" | "MINOR" | "MAJOR" | "CRITICAL";

export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Point2D {
  x: number;
  y: number;
}

export interface PreprocessingMetadata {
  originalWidth: number;
  originalHeight: number;
  scale: number;
  padX: number;
  padY: number;
}

export interface DefectDetection {
  classId: number;
  className: DefectClassName;
  confidence: number;
  bbox: BoundingBox;
  areaPixels: number;
  areaMm2: number;
  centroid: Point2D;
  severity: Exclude<SeverityLevel, "NONE">;
  aspectRatio?: number;
  orientation?: number;
  contour?: Point2D[];
  mask: Uint8Array; // Binary mask [H * W]
}

export interface ClosestDefectCandidate {
  className: DefectClassName;
  confidence: number;
}

export type InspectionState = "PASS" | "REJECT" | "INSPECTION_UNAVAILABLE" | "FRAME_SKIPPED";

export interface StageTimings {
  preprocess_ms: number;
  inference_ms: number;
  decode_ms: number;
  nms_ms: number;
  mask_ms: number;
  quantification_ms: number;
  total_cv_ms: number;
}

export interface InspectionResult {
  inspectionId: string;
  timestamp: number;
  frameId: number;
  inspectionState: InspectionState;
  defects: DefectDetection[];
  closestDefect?: ClosestDefectCandidate;
  totalDefects: number;
  rejected: boolean;
  severity: SeverityLevel;
  processingTimeMs: number;
  preprocessingTimeMs: number;
  inferenceTimeMs: number;
  postprocessingTimeMs: number;
  stageTimings?: StageTimings;
  metadata?: {
    modelHash?: string;
    modelVersion?: string;
    cameraId?: string;
    fps?: number;
    qualityStatus?: string;
    errorCode?: AIErrorCode;
    runtimeBackend?: string;
    calibrationVersion?: string;
    decisionReason?: string;
    thresholds?: {
      confidence: number;
      iou: number;
      mask: number;
    };
  };
}

export interface AIConfig {
  modelVersion: string;
  confidenceThreshold: number;
  iouThreshold: number;
  maskThreshold: number;
  inputSize: number;
  pixelsPerMm: number;
  runtime: "wasm-simd" | "webgpu" | "wasm";
  majorDefectRejectCount?: number;
  cameraId?: string;
  timeoutMs?: number;
  freezeFrameThreshold?: number;
  minBlurScore?: number;
  minFps?: number;
  maxMemoryMb?: number;
  enableClahe?: boolean;
  debugMode?: boolean;
  numThreads?: number;
  expectedChecksum?: string;
}

export interface CameraConfig {
  cameraId: string;
  resolution: [number, number];
  fps: number;
  pixelsPerMm: number;
  confidenceThreshold: number;
  iouThreshold: number;
  lens?: string;
  mountInfo?: string;
  calibrationVersion?: string;
}

export interface ModelMetadata {
  model_version: string;
  architecture: string;
  input_size: [number, number];
  quantization: string;
  classes: number;
  confidence_threshold: number;
  iou_threshold: number;
  mask_threshold?: number;
  created_at?: string;
  checksum_sha256?: string;
}

export type AIErrorCode =
  | "MODEL_LOAD_ERROR"
  | "MODEL_RUNTIME_ERROR"
  | "INVALID_INPUT"
  | "CAMERA_FRAME_INVALID"
  | "LOW_IMAGE_QUALITY"
  | "INFERENCE_TIMEOUT"
  | "POSTPROCESSING_ERROR"
  | "CALIBRATION_MISSING"
  | "CALIBRATION_INVALID"
  | "UNSUPPORTED_RUNTIME"
  | "MEMORY_PRESSURE"
  | "FRAME_DROPPED";

export interface ImageQualityMetrics {
  isValid: boolean;
  brightness: number; // 0-255 average
  contrast: number; // std deviation
  blurScore: number; // variance of laplacian
  isFrozen: boolean;
  isBlurry: boolean;
  fingerprint: string;
  reason?: string;
  errorCode?: AIErrorCode;
}

export interface RuntimeCapabilities {
  wasm: boolean;
  simd: boolean;
  threads: boolean;
  webgpu: boolean;
  sharedArrayBuffer: boolean;
  cameraApi: boolean;
  numThreads?: number;
}

export interface BenchmarkMetrics {
  meanLatencyMs: number;
  medianLatencyMs: number;
  p50LatencyMs: number;
  p95LatencyMs: number;
  p99LatencyMs: number;
  maxLatencyMs: number;
  fps: number;
  memoryMb: number;
  totalFrames: number;
}

export interface PerClassMetrics {
  className: DefectClassName;
  precision: number;
  recall: number;
  f1: number;
  mAP: number;
}
