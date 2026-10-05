import { CameraConfig, AIErrorCode } from "../types/index.js";

export class CalibrationModule {
  private calibration: CameraConfig;

  constructor(initialCalibration?: Partial<CameraConfig>) {
    this.calibration = {
      cameraId: initialCalibration?.cameraId || "CAM-01",
      resolution: initialCalibration?.resolution || [1280, 720],
      fps: initialCalibration?.fps || 30,
      pixelsPerMm: initialCalibration?.pixelsPerMm || 12.42,
      confidenceThreshold: initialCalibration?.confidenceThreshold || 0.40,
      iouThreshold: initialCalibration?.iouThreshold || 0.45,
      lens: initialCalibration?.lens || "16mm-Industrial-LowDistortion",
      mountInfo: initialCalibration?.mountInfo || "Overhead-Orthogonal-450mm",
      calibrationVersion: initialCalibration?.calibrationVersion || "CALIB-v1.0"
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
      throw new Error("CALIBRATION_INVALID: Pixel and millimeter reference lengths must be positive");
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

  public validateCalibration(): { valid: boolean; reason?: string; errorCode?: AIErrorCode } {
    if (this.calibration.pixelsPerMm === undefined || this.calibration.pixelsPerMm === null) {
      return {
        valid: false,
        reason: "CALIBRATION_MISSING: Optical calibration constant K is missing",
        errorCode: "CALIBRATION_MISSING"
      };
    }
    if (this.calibration.pixelsPerMm <= 0 || isNaN(this.calibration.pixelsPerMm)) {
      return {
        valid: false,
        reason: "CALIBRATION_INVALID: Calibration constant K must be strictly positive",
        errorCode: "CALIBRATION_INVALID"
      };
    }
    if (
      !this.calibration.resolution ||
      this.calibration.resolution[0] <= 0 ||
      this.calibration.resolution[1] <= 0
    ) {
      return {
        valid: false,
        reason: "CALIBRATION_INVALID: Camera resolution dimensions are invalid",
        errorCode: "CALIBRATION_INVALID"
      };
    }
    return { valid: true };
  }
}

