import { CameraConfig } from "../types/index.js";

export class CalibrationModule {
  private calibration: CameraConfig;

  constructor(initialCalibration?: Partial<CameraConfig>) {
    this.calibration = {
      cameraId: initialCalibration?.cameraId || "CAM-01",
      resolution: initialCalibration?.resolution || [1280, 720],
      fps: initialCalibration?.fps || 30,
      pixelsPerMm: initialCalibration?.pixelsPerMm || 12.42,
      confidenceThreshold: initialCalibration?.confidenceThreshold || 0.40,
      iouThreshold: initialCalibration?.iouThreshold || 0.45
    };
  }

  public getCalibration(): CameraConfig {
    return { ...this.calibration };
  }

  public updateCalibration(update: Partial<CameraConfig>): void {
    this.calibration = {
      ...this.calibration,
      ...update
    };
  }

  /**
   * Calibration procedure (Section 38):
   * Step 1: Known physical reference length (e.g. 100mm)
   * Step 2: Measured pixel length (e.g. 1240px)
   * Step 3: K = pixel_length / mm_length (e.g. 12.4 px/mm)
   */
  public calculatePixelsPerMm(pixelLength: number, mmLength: number): number {
    if (mmLength <= 0 || pixelLength <= 0) {
      throw new Error("Invalid calibration dimensions");
    }
    const k = pixelLength / mmLength;
    this.calibration.pixelsPerMm = Math.round(k * 100) / 100;
    return this.calibration.pixelsPerMm;
  }

  public convertPixelAreaToMm2(pixelArea: number): number {
    const k = this.calibration.pixelsPerMm;
    if (k <= 0) return 0;
    return Math.round((pixelArea / (k * k)) * 100) / 100;
  }

  public validateCalibration(): { valid: boolean; reason?: string } {
    if (this.calibration.pixelsPerMm <= 0) {
      return { valid: false, reason: "CALIBRATION_INVALID: K <= 0" };
    }
    if (this.calibration.resolution[0] <= 0 || this.calibration.resolution[1] <= 0) {
      return { valid: false, reason: "CALIBRATION_INVALID: Invalid camera resolution" };
    }
    return { valid: true };
  }
}
