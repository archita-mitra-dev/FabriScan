import { FabriScanAIEngine } from './aiEngineEntry.js';
import type { InspectionResult } from '../../../AI/src/types/index.js';
import { getActiveCalibration, getSystemModelArtifact, getSystemModels } from './apiClient';
import { cameraStateService } from './cameraState';

type CameraFrame = {
  data: Uint8ClampedArray;
  width: number;
  height: number;
};

let engine: FabriScanAIEngine | null = null;
let initialization: Promise<void> | null = null;

function numericThreshold(value: number | string | undefined, fallback: number): number {
  if (typeof value === 'number') return value;
  if (typeof value === 'string') {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) return parsed;
  }
  return fallback;
}

export function initializeAIInference(): Promise<void> {
  if (engine) return Promise.resolve();
  if (initialization) return initialization;

  cameraStateService.setAIStatus('INITIALIZING');
  initialization = (async () => {
    const [models, calibration] = await Promise.all([
      getSystemModels(),
      getActiveCalibration('CAM-01'),
    ]);
    const activeModel = models.find((model) => model.status === 'ACTIVE');
    if (!activeModel?.model_version || !activeModel.checksum_sha256) {
      throw new Error('The backend has no active model with a checksum-verified artifact.');
    }
    const pixelsPerMm = numericThreshold(calibration.pixels_per_mm, 0);
    if (!calibration.camera_id || !Number.isFinite(pixelsPerMm) || pixelsPerMm <= 0) {
      throw new Error('The active camera calibration is missing or invalid; AI inference remains disabled.');
    }

    const artifact = await getSystemModelArtifact(activeModel.model_version);
    const candidate = new FabriScanAIEngine({
      modelVersion: activeModel.model_version,
      expectedChecksum: activeModel.checksum_sha256,
      confidenceThreshold: numericThreshold(activeModel.confidence_threshold, 0.4),
      iouThreshold: numericThreshold(activeModel.iou_threshold, 0.45),
      maskThreshold: numericThreshold(activeModel.mask_threshold, 0.5),
      pixelsPerMm,
      cameraId: calibration.camera_id,
    });

    await candidate.initialize(artifact);
    engine = candidate;
    cameraStateService.setAIStatus('READY');
  })()
    .catch((error: unknown) => {
      cameraStateService.setAIStatus('NOT_CONNECTED');
      initialization = null;
      throw error instanceof Error ? error : new Error('AI model initialization failed.');
    });

  return initialization;
}

export async function inspectCameraFrame(frame: CameraFrame): Promise<InspectionResult> {
  await initializeAIInference();
  if (!engine) {
    throw new Error('AI model initialization completed without a usable inference engine.');
  }
  return engine.inspectFrame(frame.data, frame.width, frame.height);
}
