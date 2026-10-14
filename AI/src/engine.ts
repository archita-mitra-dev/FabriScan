import {
  AIConfig,
  CameraConfig,
  DefectDetection,
  InspectionResult,
  InspectionState,
  ImageQualityMetrics,
  RuntimeCapabilities,
  AIErrorCode,
  StageTimings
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
  private lastFingerprint: string | null = null;
  private consecutiveSameFingerprints = 0;
  private isProcessing = false;
  private activeBackend: "wasm-simd" | "webgpu" | "wasm" = "wasm-simd";
  private shadowInference: InferenceModule | null = null;

  constructor(customConfig?: Partial<AIConfig>) {
    this.config = { ...DEFAULT_AI_CONFIG, ...customConfig };
    this.camera = new CameraModule({
      cameraId: this.config.cameraId,
      fps: 30,
      pixelsPerMm: this.config.pixelsPerMm,
      confidenceThreshold: this.config.confidenceThreshold,
      iouThreshold: this.config.iouThreshold
    });
    this.preprocessor = new Preprocessor(
      this.config.inputSize,
      this.config.minBlurScore ?? 15.0,
      this.config.freezeFrameThreshold ?? 5,
      this.config.enableClahe ?? false
    );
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

  /**
   * Initialize AI engine: loads package metadata, checksum, thresholds and ONNX model
   */
  public async initialize(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array = "models/FS-SEG-1.0.0/model.onnx"
  ): Promise<void> {
    // 1. If path points to model or model package directory, load metadata & thresholds
    let expectedChecksum = this.config.expectedChecksum;
    let actualModelTarget: string | ArrayBuffer | Uint8Array = modelPathOrBuffer;

    if (typeof modelPathOrBuffer === "string") {
      let packageDir = modelPathOrBuffer;
      if (packageDir.endsWith(".onnx")) {
        packageDir = packageDir.substring(0, packageDir.lastIndexOf("/"));
      }

      // Try loading package artifacts (metadata.json, thresholds.json, checksum.sha256)
      try {
        if (typeof window === "undefined") {
          const fs = await import("node:fs/promises");
          const path = await import("node:path");

          try {
            const metaContent = await fs.readFile(path.join(packageDir, "metadata.json"), "utf8");
            const meta = JSON.parse(metaContent);
            if (meta.checksum_sha256) expectedChecksum = meta.checksum_sha256;
            if (meta.confidence_threshold !== undefined) this.config.confidenceThreshold = meta.confidence_threshold;
            if (meta.iou_threshold !== undefined) this.config.iouThreshold = meta.iou_threshold;
            if (meta.mask_threshold !== undefined) this.config.maskThreshold = meta.mask_threshold;
            if (meta.model_version) this.config.modelVersion = meta.model_version;
            if (meta.input_size && Array.isArray(meta.input_size)) this.config.inputSize = meta.input_size[0];
          } catch {}

          try {
            const threshContent = await fs.readFile(path.join(packageDir, "thresholds.json"), "utf8");
            const thresh = JSON.parse(threshContent);
            if (thresh.confidence_threshold !== undefined) this.config.confidenceThreshold = thresh.confidence_threshold;
            if (thresh.iou_threshold !== undefined) this.config.iouThreshold = thresh.iou_threshold;
            if (thresh.mask_threshold !== undefined) this.config.maskThreshold = thresh.mask_threshold;
            if (thresh.max_major_defects !== undefined) this.config.majorDefectRejectCount = thresh.max_major_defects;
          } catch {}

          try {
            const checksumContent = await fs.readFile(path.join(packageDir, "checksum.sha256"), "utf8");
            const match = checksumContent.trim().match(/^([a-fA-F0-9]{64})/);
            if (match) {
              expectedChecksum = match[1];
            }
          } catch {}
        } else if (typeof fetch !== "undefined") {
          // Browser environment: fetch package artifacts from packageDir URL
          try {
            const metaRes = await fetch(`${packageDir}/metadata.json`);
            if (metaRes.ok) {
              const meta = await metaRes.json();
              if (meta.checksum_sha256) expectedChecksum = meta.checksum_sha256;
              if (meta.confidence_threshold !== undefined) this.config.confidenceThreshold = meta.confidence_threshold;
              if (meta.iou_threshold !== undefined) this.config.iouThreshold = meta.iou_threshold;
              if (meta.mask_threshold !== undefined) this.config.maskThreshold = meta.mask_threshold;
              if (meta.model_version) this.config.modelVersion = meta.model_version;
              if (meta.input_size && Array.isArray(meta.input_size)) this.config.inputSize = meta.input_size[0];
            }
          } catch {}

          try {
            const threshRes = await fetch(`${packageDir}/thresholds.json`);
            if (threshRes.ok) {
              const thresh = await threshRes.json();
              if (thresh.confidence_threshold !== undefined) this.config.confidenceThreshold = thresh.confidence_threshold;
              if (thresh.iou_threshold !== undefined) this.config.iouThreshold = thresh.iou_threshold;
              if (thresh.mask_threshold !== undefined) this.config.maskThreshold = thresh.mask_threshold;
              if (thresh.max_major_defects !== undefined) this.config.majorDefectRejectCount = thresh.max_major_defects;
            }
          } catch {}

          try {
            const csRes = await fetch(`${packageDir}/checksum.sha256`);
            if (csRes.ok) {
              const csText = await csRes.text();
              const match = csText.trim().match(/^([a-fA-F0-9]{64})/);
              if (match) {
                expectedChecksum = match[1];
              }
            }
          } catch {}
        }
      } catch {}

      // Sync updated config to submodules
      this.postprocessor.setThresholds(this.config.confidenceThreshold, this.config.iouThreshold);
      this.segmentation.setMaskThreshold(this.config.maskThreshold);
    } else if (!expectedChecksum && typeof window === "undefined") {
      // Buffer provided without a checksum: attempt to load from the default model package
      // (e.g., when the caller reads model.onnx manually and passes it as ArrayBuffer)
      try {
        const fs = await import("node:fs/promises");
        const path = await import("node:path");
        const defaultPkgDir = "models/FS-SEG-1.0.0";

        try {
          const metaContent = await fs.readFile(path.join(defaultPkgDir, "metadata.json"), "utf8");
          const meta = JSON.parse(metaContent);
          if (meta.checksum_sha256) expectedChecksum = meta.checksum_sha256;
          if (meta.confidence_threshold !== undefined) this.config.confidenceThreshold = meta.confidence_threshold;
          if (meta.iou_threshold !== undefined) this.config.iouThreshold = meta.iou_threshold;
          if (meta.mask_threshold !== undefined) this.config.maskThreshold = meta.mask_threshold;
          if (meta.model_version) this.config.modelVersion = meta.model_version;
          if (meta.input_size && Array.isArray(meta.input_size)) this.config.inputSize = meta.input_size[0];
        } catch {}

        try {
          const threshContent = await fs.readFile(path.join(defaultPkgDir, "thresholds.json"), "utf8");
          const thresh = JSON.parse(threshContent);
          if (thresh.confidence_threshold !== undefined) this.config.confidenceThreshold = thresh.confidence_threshold;
          if (thresh.iou_threshold !== undefined) this.config.iouThreshold = thresh.iou_threshold;
          if (thresh.mask_threshold !== undefined) this.config.maskThreshold = thresh.mask_threshold;
          if (thresh.max_major_defects !== undefined) this.config.majorDefectRejectCount = thresh.max_major_defects;
        } catch {}

        if (!expectedChecksum) {
          try {
            const checksumContent = await fs.readFile(path.join(defaultPkgDir, "checksum.sha256"), "utf8");
            const match = checksumContent.trim().match(/^([a-fA-F0-9]{64})/);
            if (match) expectedChecksum = match[1];
          } catch {}
        }

        this.postprocessor.setThresholds(this.config.confidenceThreshold, this.config.iouThreshold);
        this.segmentation.setMaskThreshold(this.config.maskThreshold);
      } catch {}
    }

    // Fail-closed verification (FIX 4 & MSIL-FS-SRS-2026-V1.0 Section 96)
    if (!expectedChecksum) {
      throw new Error(
        "MODEL_LOAD_ERROR: Cryptographic model checksum missing. Fail-closed verification requires expected checksum."
      );
    }

    // 2. Validate calibration at initialization (Fail-safe principle)
    const calibValidation = this.calibration.validateCalibration();
    if (!calibValidation.valid) {
      throw new Error(calibValidation.reason || "CALIBRATION_INVALID: Initial optical calibration failed");
    }

    // 3. Detect hardware capabilities and select execution backend
    const caps = await this.runtime.detectCapabilities();
    this.activeBackend = await this.runtime.selectBackend(this.config.runtime === "webgpu");
    if (caps.numThreads) {
      this.inference.setNumThreads(caps.numThreads);
    }

    // 4. Load ONNX model and verify SHA-256 integrity
    await this.inference.loadModel(actualModelTarget, this.activeBackend, expectedChecksum);

    // 5. Warm up engine (excluded from production frame latency budget)
    await this.inference.warmup(3);
  }

  public getInferenceModule(): InferenceModule {
    return this.inference;
  }

  public setInferenceSession(mockSession: any): void {
    this.inference.setSession(mockSession);
  }

  public getConfig(): AIConfig {
    return { ...this.config };
  }

  /**
   * Set configuration with optional authorization check for sensitive thresholds
   */
  public setConfig(
    newConfig: Partial<AIConfig>,
    auth?: { authorized?: boolean } | boolean
  ): void {
    const isAuthorized = auth === true || (typeof auth === "object" && auth?.authorized === true);

    const sensitiveFields: (keyof AIConfig)[] = [
      "confidenceThreshold",
      "iouThreshold",
      "maskThreshold",
      "pixelsPerMm",
      "majorDefectRejectCount"
    ];

    const hasSensitiveUpdate = sensitiveFields.some(f => newConfig[f] !== undefined);
    if (hasSensitiveUpdate && !isAuthorized) {
      console.warn("Unauthorized attempt to modify critical AI quality thresholds. Operation rejected.");
      return;
    }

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
    if (
      this.config.minBlurScore !== undefined ||
      this.config.freezeFrameThreshold !== undefined ||
      this.config.enableClahe !== undefined
    ) {
      this.preprocessor.setOptions({
        minBlurScore: this.config.minBlurScore,
        freezeThreshold: this.config.freezeFrameThreshold,
        enableClahe: this.config.enableClahe
      });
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

  public async loadShadowModel(
    modelPathOrBuffer: string | ArrayBuffer | Uint8Array,
    expectedChecksum?: string
  ): Promise<void> {
    this.shadowInference = new InferenceModule();
    await this.shadowInference.loadModel(modelPathOrBuffer, this.activeBackend, expectedChecksum);
    await this.shadowInference.warmup(2);
  }

  public getShadowInferenceModule(): InferenceModule | null {
    return this.shadowInference;
  }

  /**
   * Admin-only Benchmark Runner (Section 103-106)
   */
  public async runBenchmark(
    frames: (Uint8Array | Uint8ClampedArray)[],
    width = 640,
    height = 640
  ): Promise<import("./types/index.js").BenchmarkMetrics> {
    for (const frame of frames) {
      await this.inspectFrame(frame, width, height);
    }
    return this.diagnostics.getBenchmarkMetrics();
  }

  /**
   * Main End-to-End Perception Pipeline:
   * 1. Calibration Validation (Fail-safe: Unknown is not Pass)
   * 2. Frame Acquisition & Quality Validation (Blur, Freeze, Saturation)
   * 3. Aspect-Ratio Preserving Letterbox & CHW Normalization
   * 4. ONNX Model Inference (INT8 WASM SIMD / WebGPU)
   * 5. Tensor Decoding & NMS Suppression
   * 6. Bilinear Inverse Mask Reconstruction & Geometry Quantification (mm²)
   * 7. Multi-frame Temporal Defect Tracking
   * 8. Deterministic Severity & Rejection Decision Rule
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

    // 0. Memory pressure check (Fail-safe against memory leaks, Section 62)
    const memUsage = this.diagnostics.getMemoryUsageMb();
    if (memUsage > (this.config.maxMemoryMb || 450)) {
      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        inspectionState: "INSPECTION_UNAVAILABLE",
        defects: [],
        totalDefects: 0,
        rejected: true,
        severity: "NONE",
        processingTimeMs: 0,
        preprocessingTimeMs: 0,
        inferenceTimeMs: 0,
        postprocessingTimeMs: 0,
        metadata: {
          modelVersion: this.config.modelVersion,
          modelHash: this.inference.getModelChecksum(),
          cameraId: this.config.cameraId,
          runtimeBackend: this.activeBackend,
          errorCode: "MEMORY_PRESSURE",
          decisionReason: `MEMORY_PRESSURE: Heap usage ${memUsage}MB exceeded limit ${this.config.maxMemoryMb || 450}MB`
        }
      };
    }

    // 0b. Low FPS detection
    if (this.camera.isLowFPS()) {
      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        inspectionState: "INSPECTION_UNAVAILABLE",
        defects: [],
        totalDefects: 0,
        rejected: true,
        severity: "NONE",
        processingTimeMs: 0,
        preprocessingTimeMs: 0,
        inferenceTimeMs: 0,
        postprocessingTimeMs: 0,
        metadata: {
          modelVersion: this.config.modelVersion,
          modelHash: this.inference.getModelChecksum(),
          cameraId: this.config.cameraId,
          runtimeBackend: this.activeBackend,
          errorCode: "CAMERA_FRAME_INVALID",
          decisionReason: `LOW_FPS: Measured FPS ${this.camera.getMeasuredFPS()} is below threshold`
        }
      };
    }

    // Latest-frame-wins strategy: Drop stale frame if busy (FIX 5)
    if (this.isProcessing) {
      const elapsed = performance.now() - overallStart;
      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        inspectionState: "FRAME_SKIPPED",
        defects: [],
        totalDefects: 0,
        rejected: false,
        severity: "NONE",
        processingTimeMs: Math.round(elapsed * 10) / 10,
        preprocessingTimeMs: 0,
        inferenceTimeMs: 0,
        postprocessingTimeMs: 0,
        metadata: {
          modelVersion: this.config.modelVersion,
          modelHash: this.inference.getModelChecksum(),
          cameraId: this.config.cameraId,
          errorCode: "FRAME_DROPPED",
          runtimeBackend: this.activeBackend,
          decisionReason: "FRAME_DROPPED_CONCURRENCY_PRESSURE"
        }
      };
    }

    this.isProcessing = true;

    try {
      // 1. Validate Optical Calibration (Section 38 & 96)
      const calibValidation = this.calibration.validateCalibration();
      if (!calibValidation.valid) {
        const elapsed = performance.now() - overallStart;
        this.diagnostics.recordLatency(elapsed);
        return {
          inspectionId,
          timestamp: Date.now(),
          frameId,
          inspectionState: "INSPECTION_UNAVAILABLE",
          defects: [],
          totalDefects: 0,
          rejected: true,
          severity: "NONE",
          processingTimeMs: Math.round(elapsed * 10) / 10,
          preprocessingTimeMs: 0,
          inferenceTimeMs: 0,
          postprocessingTimeMs: 0,
          metadata: {
            modelVersion: this.config.modelVersion,
            modelHash: this.inference.getModelChecksum(),
            cameraId: this.config.cameraId,
            fps: this.diagnostics.getFPS(),
            runtimeBackend: this.activeBackend,
            qualityStatus: calibValidation.reason,
            errorCode: calibValidation.errorCode || "CALIBRATION_INVALID",
            decisionReason: calibValidation.reason
          }
        };
      }

      // 2. Image Quality Gate (Blur, Freeze, Exposure - Section 23-25, 96)
      const currentFingerprint = this.preprocessor.computePerceptualHash(imageData, width, height);
      if (currentFingerprint === this.lastFingerprint) {
        this.consecutiveSameFingerprints++;
      } else {
        this.consecutiveSameFingerprints = 1;
        this.lastFingerprint = currentFingerprint;
      }

      const qualityMetrics: ImageQualityMetrics = this.preprocessor.validateFrame(
        imageData,
        width,
        height,
        this.consecutiveSameFingerprints
      );

      if (!qualityMetrics.isValid) {
        const elapsed = performance.now() - overallStart;
        this.diagnostics.recordLatency(elapsed);

        return {
          inspectionId,
          timestamp: Date.now(),
          frameId,
          inspectionState: "INSPECTION_UNAVAILABLE",
          defects: [],
          totalDefects: 0,
          rejected: true,
          severity: "NONE",
          processingTimeMs: Math.round(elapsed * 10) / 10,
          preprocessingTimeMs: Math.round(elapsed * 10) / 10,
          inferenceTimeMs: 0,
          postprocessingTimeMs: 0,
          metadata: {
            modelVersion: this.config.modelVersion,
            modelHash: this.inference.getModelChecksum(),
            cameraId: this.config.cameraId,
            fps: this.diagnostics.getFPS(),
            runtimeBackend: this.activeBackend,
            qualityStatus: qualityMetrics.reason,
            errorCode: qualityMetrics.errorCode || "CAMERA_FRAME_INVALID",
            decisionReason: qualityMetrics.reason
          }
        };
      }

      // 3. Preprocessing & Letterboxing (Section 17-21)
      const preStart = performance.now();
      const letterboxMeta = this.preprocessor.calculateLetterbox(width, height);
      const planarTensor = this.preprocessor.process(imageData, width, height, letterboxMeta);
      const preprocessTime = performance.now() - preStart;

      // 4. Model Inference (Section 51-57)
      const inferStart = performance.now();
      let inferenceOutputs;
      try {
        inferenceOutputs = await this.inference.infer(
          planarTensor,
          this.config.timeoutMs ?? 10000
        );
      } catch (err: any) {
        const elapsed = performance.now() - overallStart;
        const isTimeout = err.message && err.message.includes("TIMEOUT");
        const errorCode: AIErrorCode = isTimeout ? "INFERENCE_TIMEOUT" : "MODEL_RUNTIME_ERROR";

        if (isTimeout) {
          try {
            await this.inference.reinitialize();
          } catch {}
        }

        return {
          inspectionId,
          timestamp: Date.now(),
          frameId,
          inspectionState: "INSPECTION_UNAVAILABLE",
          defects: [],
          totalDefects: 0,
          rejected: true,
          severity: "NONE",
          processingTimeMs: Math.round(elapsed * 10) / 10,
          preprocessingTimeMs: Math.round(preprocessTime * 10) / 10,
          inferenceTimeMs: Math.round((performance.now() - inferStart) * 10) / 10,
          postprocessingTimeMs: 0,
          metadata: {
            modelVersion: this.config.modelVersion,
            modelHash: this.inference.getModelChecksum(),
            cameraId: this.config.cameraId,
            fps: this.diagnostics.getFPS(),
            runtimeBackend: this.activeBackend,
            errorCode,
            decisionReason: err.message
          }
        };
      }
      const inferenceTime = performance.now() - inferStart;

      // 5. Postprocessing Stage
      const postStart = performance.now();
      let decodeTime = 0;
      let nmsTime = 0;
      let maskTime = 0;
      let quantTime = 0;
      const finalDefects: DefectDetection[] = [];

      try {
        // Decode raw tensor
        const decodeStart = performance.now();
        const rawDetections = this.postprocessor.decode(inferenceOutputs.output0);
        decodeTime = performance.now() - decodeStart;

        // Apply Non-Maximum Suppression (NMS)
        const nmsStart = performance.now();
        const filteredDetections = this.postprocessor.applyNMS(rawDetections);
        nmsTime = performance.now() - nmsStart;

        // Mask Reconstruction and Quantification
        const pixelsPerMm = this.calibration.getCalibration().pixelsPerMm;

        for (const raw of filteredDetections) {
          const mStart = performance.now();
          const reconstructedProtoMask = this.segmentation.reconstructMask(
            raw.maskCoeffs,
            inferenceOutputs.output1
          );

          const processedMask = this.segmentation.processMaskToOriginal(
            reconstructedProtoMask,
            raw.bbox,
            letterboxMeta
          );
          maskTime += (performance.now() - mStart);

          const qStart = performance.now();
          const restoredBBox = this.postprocessor.restoreCoordinates(raw.bbox, letterboxMeta);

          const geometry = this.quantification.calculateGeometry(
            processedMask.mask,
            processedMask.width,
            processedMask.height,
            restoredBBox,
            pixelsPerMm
          );

          // Drop detection if mask is completely empty (no bbox-area fallback)
          if (geometry.areaPixels === 0) {
            continue;
          }

          const severity = this.severity.classifySeverity(raw.className, geometry.areaMm2);
          quantTime += (performance.now() - qStart);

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
      } catch (postErr: any) {
        const elapsed = performance.now() - overallStart;
        return {
          inspectionId,
          timestamp: Date.now(),
          frameId,
          inspectionState: "INSPECTION_UNAVAILABLE",
          defects: [],
          totalDefects: 0,
          rejected: true,
          severity: "NONE",
          processingTimeMs: Math.round(elapsed * 10) / 10,
          preprocessingTimeMs: Math.round(preprocessTime * 10) / 10,
          inferenceTimeMs: Math.round(inferenceTime * 10) / 10,
          postprocessingTimeMs: Math.round((performance.now() - postStart) * 10) / 10,
          metadata: {
            modelVersion: this.config.modelVersion,
            modelHash: this.inference.getModelChecksum(),
            cameraId: this.config.cameraId,
            runtimeBackend: this.activeBackend,
            errorCode: "POSTPROCESSING_ERROR",
            decisionReason: postErr.message
          }
        };
      }

      // 6. Temporal Defect Tracking
      this.tracking.update(finalDefects, Date.now());

      const postprocessTime = performance.now() - postStart;
      const totalProcessingTime = performance.now() - overallStart;
      const closestDefect = finalDefects.length === 0
        ? this.postprocessor.getClosestCandidate(inferenceOutputs.output0)
        : undefined;

      this.diagnostics.recordLatency(totalProcessingTime);

      // 7. Deterministic Rejection Decision Rule (Section 43, 98, 99)
      const decision = this.severity.evaluateInspectionDecision(
        finalDefects,
        this.config.majorDefectRejectCount || 3
      );

      const inspectionState: InspectionState = decision.rejected ? "REJECT" : "PASS";

      const stageTimings: StageTimings = {
        preprocess_ms: Math.round(preprocessTime * 10) / 10,
        inference_ms: Math.round(inferenceTime * 10) / 10,
        decode_ms: Math.round(decodeTime * 10) / 10,
        nms_ms: Math.round(nmsTime * 10) / 10,
        mask_ms: Math.round(maskTime * 10) / 10,
        quantification_ms: Math.round(quantTime * 10) / 10,
        total_cv_ms: Math.round(totalProcessingTime * 10) / 10
      };

      return {
        inspectionId,
        timestamp: Date.now(),
        frameId,
        inspectionState,
        defects: finalDefects,
        closestDefect: closestDefect
          ? {
              className: closestDefect.className,
              confidence: Math.round(closestDefect.confidence * 10000) / 10000
            }
          : undefined,
        totalDefects: finalDefects.length,
        rejected: decision.rejected,
        severity: decision.overallSeverity,
        processingTimeMs: Math.round(totalProcessingTime * 10) / 10,
        preprocessingTimeMs: Math.round(preprocessTime * 10) / 10,
        inferenceTimeMs: Math.round(inferenceTime * 10) / 10,
        postprocessingTimeMs: Math.round(postprocessTime * 10) / 10,
        stageTimings,
        metadata: {
          modelVersion: this.config.modelVersion,
          modelHash: this.inference.getModelChecksum(),
          cameraId: this.config.cameraId,
          fps: this.diagnostics.getFPS(),
          runtimeBackend: this.activeBackend,
          calibrationVersion: this.calibration.getCalibration().calibrationVersion,
          decisionReason: decision.reason,
          thresholds: {
            confidence: this.config.confidenceThreshold,
            iou: this.config.iouThreshold,
            mask: this.config.maskThreshold
          }
        }
      };
    } finally {
      this.isProcessing = false;
    }
  }

  public async dispose(): Promise<void> {
    await this.inference.dispose();
    this.camera.stop();
    this.tracking.reset();
    this.diagnostics.reset();
  }
}
