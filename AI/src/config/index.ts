import { DefectClassName, AIConfig } from "../types/index.js";

export const DEFECT_CLASSES: Record<number, DefectClassName> = {
  0: "crazing",
  1: "inclusion",
  2: "patches",
  3: "pitted_surface",
  4: "rolled_in_scale",
  5: "scratches"
};

export const CLASS_TO_ID: Record<DefectClassName, number> = {
  crazing: 0,
  inclusion: 1,
  patches: 2,
  pitted_surface: 3,
  rolled_in_scale: 4,
  scratches: 5
};

export const DEFAULT_AI_CONFIG: AIConfig = {
  modelVersion: "FS-SEG-1.0.0",
  confidenceThreshold: 0.40,
  iouThreshold: 0.45,
  maskThreshold: 0.50,
  inputSize: 640,
  pixelsPerMm: 12.42,
  runtime: "wasm-simd",
  majorDefectRejectCount: 3,
  cameraId: "CAM-01",
  timeoutMs: 10000
};
