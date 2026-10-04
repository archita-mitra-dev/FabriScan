import {
  AIConfig,
  CameraConfig,
  DefectDetection,
  InspectionResult,
  ImageQualityMetrics,
  RuntimeCapabilities
} from "./types/index.js";
import { DEFAULT_AI_CONFIG } from "./config/index.js";
import { CameraModule } from "./camera/index.js";
import { Preprocessor } from "./preprocessing/index.js";
import { InferenceModule } from "./inference/index.js";
import { Postprocessor, RawDetection } from "./postprocessing/index.js";
import { SegmentationModule } from "./segmentation/index.js";
import { QuantificationModule } from "./quantification/index.js";
import { SeverityModule } from "./severity/index.js";
import { TrackingModule, TrackedDefect } from "./tracking/index.js";
import { CalibrationModule } from "./calibration/index.js";
import { RuntimeModule } from "./runtime/index.js";
import { DiagnosticsModule } from "./diagnostics/index.js";

export class FabriScanAIEngine {
  private config: AIConfig;
  private camera: CameraModule;
  private preprocessor: Preprocessor;
  private inference: InferenceModule;
  private postprocessor: Postprocessor;
  private segmentation: SegmentationModule;
  private quantification: QuantificationModule;
  private severity: SeverityModule;
  private tracking: TrackingModule;
  private calibration: CalibrationModule;
  private runtime: RuntimeModule;
  private diagnostics: DiagnosticsModule;

  private frameCounter = 0;
  private lastFrameHash = 0;
  private isProcessing = false;

  constructor(customConfig?: Partial<AIConfig>) {
    this.config = { ...DEFAULT_AI_CONFIG, ...customConfig };
    this.camera = new CameraModule({
      cameraId: this.config.cameraId,
      fps: 30,
      pixelsPerMm: this.config.pixelsPerMm,
      confidenceThreshold: this.config.confidenceThreshold,
      iouThreshold: this.config.iouThreshold
    });
    this.preprocessor = new Preprocessor(this.config.inputSize);
    this.inference = new InferenceModule();
    this.postprocessor = new Postprocessor(
      this.config.confidenceThreshold,
      this.config.iouThreshold
    );
    this.segmentation = new SegmentationModule(this.config.maskThreshold);
    this.quantification = new QuantificationModule();
    this.severity = new SeverityModule();
    this.tracking = new TrackingModule();
    this.calibration = new CalibrationModule({
      cameraId: this.config.cameraId,
      pixelsPerMm: this.config.pixelsPerMm,
      confidenceThreshold: this.config.confidenceThreshold,
      iouThreshold: this.config.iouThreshold
    });
    this.runtime = new RuntimeModule();
    this.diagnostics = new DiagnosticsModule();
  }

  public async initialize(modelPathOrBuffer: string | ArrayBuffer = "models/FS-SEG-1.0.0/model.onnx"): Promise<void> {
    const selectedBackend = await this.runtime.selectBackend(this.config.runtime === "webgpu");
    await this.inference.loadModel(modelPathOrBuffer, selectedBackend);
    await this.inference.warmup(3);
  }

  public getConfig(): AIConfig {
    return { ...this.config };
  }

  public setConfig(newConfig: Partial<AIConfig>): void {
    this.config = { ...this.config, ...newConfig };
    if (this.config.confidenceThreshold !== undefined && this.config.iouThreshold !== undefined) {
      this.postprocessor.setThresholds(this.config.confidenceThreshold, this.config.iouThreshold);
    }
    if (this.config.maskThreshold !== undefined) {
      this.segmentation.setMaskThreshold(this.config.maskThreshold);
    }
    if (this.config.pixelsPerMm !== undefined) {
      this.calibration.updateCalibration({ pixelsPerMm: this.config.pixelsPerMm });
    }
  }

  public getCameraModule(): CameraModule {
    return this.camera;
  }

  public getTrackingModule(): TrackingModule {
    return this.tracking;
  }

  public getCalibrationModule(): CalibrationModule {
    return this.calibration;
  }

  public getDiagnosticsModule(): DiagnosticsModule {
    return this.diagnostics;
  }

  public getSeverityModule(): SeverityModule {
    return this.severity;
  }

  public getRuntimeModule(): RuntimeModule {
    return this.runtime;
  }

  /**
   * Main End-to-End Perception Pipeline:
   * 1. Frame Acquisition & Quality Validation
   * 2. Aspect-Ratio Preserving Letterbox & CHW Normalization
   * 3. ONNX Model Inference (INT8 WASM SIMD / WebGPU)
   * 4. Confidence Filtering & NMS
   * 5. Mask Reconstruction & Padding Removal
   * 6. Defect Quantification (pixel -> mm² using Calibration K)
   * 7. Multi-frame Tracking (Temporal Consistency - Section 100)
   * 8. Deterministic Severity & Rejection Decision Rule (Section 41-43, 98)
   */
  public async inspectFrame(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number
  ): Promise<InspectionResult> {
    const overallStart = performance.now();
    this.frameCounter++;
    const frameId = this.frameCounter;
    const inspectionId = `INSP-${Date.now()}-${frameId}`;
    this.diagnostics.recordFrame();

    // 1. Image Quality Gate (Section 23, 24, 25)
    const qualityMetrics: ImageQualityMetrics = this.preprocessor.validateFrame(
      imageData,
      width,
      height,
      this.lastFrameHash
    );

    if (!qualityMetrics.isValid) {
      const elapsed = performance.now() - overallStart;
      this.diagnostics.recordLatency(elapsed);

      // AI Fail-Safe Principle (Section 96): Unknown is NOT Pass -> Flag inspection invalid
      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        defects: [],
        totalDefects: 0,
        rejected: true, // Reject/Degrade under corrupt frame
        severity: "CRITICAL",
        processingTimeMs: Math.round(elapsed * 10) / 10,
        preprocessingTimeMs: Math.round(elapsed * 10) / 10,
        inferenceTimeMs: 0,
        postprocessingTimeMs: 0,
        metadata: {
          qualityStatus: qualityMetrics.reason,
          errorCode: (qualityMetrics.reason as any) || "CAMERA_FRAME_INVALID"
        }
      };
    }

    // 2. Preprocessing & Letterbox (Section 17-21)
    const preStart = performance.now();
    const letterboxMeta = this.preprocessor.calculateLetterbox(width, height);
    const planarTensor = this.preprocessor.process(imageData, width, height, letterboxMeta);
    const preprocessTime = performance.now() - preStart;

    // 3. Inference (Section 51-57)
    const inferStart = performance.now();
    let inferenceOutputs;
    try {
      inferenceOutputs = await this.inference.infer(planarTensor, 100);
    } catch (err: any) {
      const elapsed = performance.now() - overallStart;
      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        defects: [],
        totalDefects: 0,
        rejected: true, // Fail-safe rejection on inference failure/timeout (Section 95)
        severity: "CRITICAL",
        processingTimeMs: Math.round(elapsed * 10) / 10,
        preprocessingTimeMs: Math.round(preprocessTime * 10) / 10,
        inferenceTimeMs: Math.round((performance.now() - inferStart) * 10) / 10,
        postprocessingTimeMs: 0,
        metadata: {
          errorCode: err.message.includes("TIMEOUT") ? "INFERENCE_TIMEOUT" : "MODEL_RUNTIME_ERROR"
        }
      };
    }
    const inferenceTime = performance.now() - inferStart;

    // 4. Postprocessing (NMS + Decoding - Section 30, 126)
    const postStart = performance.now();
    const rawDetections = this.postprocessor.decode(inferenceOutputs.output0);
    const filteredDetections = this.postprocessor.applyNMS(rawDetections);

    // 5. Mask Reconstruction, Defect Quantification & Geometry (Section 31-37, 127, 128)
    const finalDefects: DefectDetection[] = [];
    const pixelsPerMm = this.calibration.getCalibration().pixelsPerMm;

    for (const raw of filteredDetections) {
      // Reconstruct prototype mask
      const reconstructedProtoMask = this.segmentation.reconstructMask(
        raw.maskCoeffs,
        inferenceOutputs.output1
      );

      // Crop, threshold, remove letterbox padding to match original image dimensions
      const processedMask = this.segmentation.processMaskToOriginal(
        reconstructedProtoMask,
        raw.bbox,
        letterboxMeta
      );

      // Restore bbox to original camera coordinates
      const restoredBBox = this.postprocessor.restoreCoordinates(raw.bbox, letterboxMeta);

      // Defect geometry & pixel -> mm² conversion
      const geometry = this.quantification.calculateGeometry(
        processedMask.mask,
        processedMask.width,
        processedMask.height,
        restoredBBox,
        pixelsPerMm
      );

      // Deterministic severity rule evaluation (Section 42)
      const severity = this.severity.classifySeverity(raw.className, geometry.areaMm2);

      finalDefects.push({
        classId: raw.classId,
        className: raw.className,
        confidence: Math.round(raw.confidence * 10000) / 10000,
        bbox: restoredBBox,
        areaPixels: geometry.areaPixels,
        areaMm2: geometry.areaMm2,
        centroid: geometry.centroid,
        severity,
        aspectRatio: geometry.aspectRatio,
        orientation: geometry.orientation,
        contour: processedMask.contour,
        mask: processedMask.mask
      });
    }

    // 6. Temporal Multi-Frame Defect Tracking (Section 100)
    this.tracking.update(finalDefects, Date.now());

    const postprocessTime = performance.now() - postStart;
    const totalProcessingTime = performance.now() - overallStart;

    this.diagnostics.recordLatency(totalProcessingTime);

    // 7. Overall Inspection Decision (AI vs Rejection Rule Separation - Section 43, 98, 99)
    const decision = this.severity.evaluateInspectionDecision(
      finalDefects,
      this.config.majorDefectRejectCount || 3
    );

    return {
      inspectionId,
      timestamp: Date.now(),
      frameId,
      defects: finalDefects,
      totalDefects: finalDefects.length,
      rejected: decision.rejected,
      severity: decision.overallSeverity,
      processingTimeMs: Math.round(totalProcessingTime * 10) / 10,
      preprocessingTimeMs: Math.round(preprocessTime * 10) / 10,
      inferenceTimeMs: Math.round(inferenceTime * 10) / 10,
      postprocessingTimeMs: Math.round(postprocessTime * 10) / 10,
      metadata: {
        modelVersion: this.config.modelVersion,
        cameraId: this.config.cameraId,
        fps: this.diagnostics.getFPS()
      }
    };
  }

  public async dispose(): Promise<void> {
    await this.inference.dispose();
    this.camera.stop();
    this.tracking.reset();
    this.diagnostics.reset();
  }
}
