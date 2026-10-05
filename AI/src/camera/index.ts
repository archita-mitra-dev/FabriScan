import { CameraConfig, ImageQualityMetrics, AIErrorCode } from "../types/index.js";

export interface FrameBufferItem {
  id: number;
  timestamp: number;
  data: Uint8ClampedArray | Uint8Array;
  width: number;
  height: number;
  isDownscaled?: boolean;
}

export class CameraModule {
  private mediaStream: MediaStream | null = null;
  private videoElement: HTMLVideoElement | null = null;
  private canvasElement: HTMLCanvasElement | null = null;
  private canvasCtx: CanvasRenderingContext2D | null = null;
  private config: CameraConfig;

  // 5-second ring buffer (Section 61, 62)
  private ringBuffer: FrameBufferItem[] = [];
  private ringBufferCapacity: number;
  private isCapturing = false;
  private frameSeq = 0;
  private lastCapturedTimestamp = 0;
  private frameTimestamps: number[] = [];
  private measuredFps = 30;
  private minFps = 10;

  constructor(config?: Partial<CameraConfig> & { minFps?: number }) {
    this.config = {
      cameraId: config?.cameraId || "CAM-01",
      resolution: config?.resolution || [1280, 720],
      fps: config?.fps || 30,
      pixelsPerMm: config?.pixelsPerMm || 12.42,
      confidenceThreshold: config?.confidenceThreshold || 0.40,
      iouThreshold: config?.iouThreshold || 0.45,
      lens: config?.lens || "16mm-Industrial-LowDistortion",
      mountInfo: config?.mountInfo || "Overhead-Orthogonal-450mm",
      calibrationVersion: config?.calibrationVersion || "CALIB-v1.0"
    };

    if (config?.minFps) {
      this.minFps = config.minFps;
    }

    // Dynamic capacity derived from FPS (default 5s * FPS)
    this.measuredFps = this.config.fps;
    this.ringBufferCapacity = Math.max(10, Math.round(this.measuredFps * 5));
  }

  public async initializeCamera(preferFront = false): Promise<void> {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      throw new Error("CAMERA_API_UNAVAILABLE: Browser does not support getUserMedia.");
    }

    const constraints: MediaStreamConstraints = {
      video: {
        width: { ideal: this.config.resolution[0] },
        height: { ideal: this.config.resolution[1] },
        frameRate: { ideal: this.config.fps },
        facingMode: preferFront ? "user" : "environment"
      },
      audio: false
    };

    try {
      this.mediaStream = await navigator.mediaDevices.getUserMedia(constraints);
      if (typeof document !== "undefined") {
        this.videoElement = document.createElement("video");
        this.videoElement.srcObject = this.mediaStream;
        this.videoElement.playsInline = true;
        this.videoElement.muted = true;
        await this.videoElement.play();

        this.canvasElement = document.createElement("canvas");
        this.canvasElement.width = this.config.resolution[0];
        this.canvasElement.height = this.config.resolution[1];
        this.canvasCtx = this.canvasElement.getContext("2d", { willReadFrequently: true });
      }
      this.isCapturing = true;
    } catch (err: any) {
      throw new Error(`CAMERA_INITIALIZE_ERROR: ${err.message}`);
    }
  }

  /**
   * Captures latest frame from camera stream.
   * Full-resolution frame is returned for inspection;
   * A downscaled copy (320x180) is saved into the 5s ring buffer to guarantee < 450MB heap usage.
   */
  public captureFrame(): FrameBufferItem | null {
    if (!this.videoElement || !this.canvasCtx || !this.canvasElement) {
      return null;
    }

    const w = this.canvasElement.width;
    const h = this.canvasElement.height;
    this.canvasCtx.drawImage(this.videoElement, 0, 0, w, h);
    const imgData = this.canvasCtx.getImageData(0, 0, w, h);

    const now = performance.now();
    this.frameSeq++;

    // Track FPS
    this.recordFrameTimestamp(now);

    const fullResItem: FrameBufferItem = {
      id: this.frameSeq,
      timestamp: now,
      data: imgData.data,
      width: w,
      height: h,
      isDownscaled: false
    };

    // Downscale for playback buffer to stay well under 450 MB target (Section 61, 62)
    const downscaledItem = this.downscaleForPlayback(fullResItem);
    this.pushToRingBuffer(downscaledItem);
    this.lastCapturedTimestamp = now;

    return fullResItem;
  }

  /**
   * Fast downscaler (320x180) for memory-efficient 5s ring buffer
   */
  public downscaleForPlayback(frame: FrameBufferItem, targetW = 320, targetH = 180): FrameBufferItem {
    if (frame.width <= targetW && frame.height <= targetH) {
      return frame;
    }

    const downscaledData = new Uint8ClampedArray(targetW * targetH * 4);
    const scaleX = frame.width / targetW;
    const scaleY = frame.height / targetH;

    for (let dy = 0; dy < targetH; dy++) {
      const sy = Math.floor(dy * scaleY);
      const srcRow = sy * frame.width;
      const dstRow = dy * targetW;

      for (let dx = 0; dx < targetW; dx++) {
        const sx = Math.floor(dx * scaleX);
        const srcIdx = (srcRow + sx) * 4;
        const dstIdx = (dstRow + dx) * 4;

        downscaledData[dstIdx] = frame.data[srcIdx];
        downscaledData[dstIdx + 1] = frame.data[srcIdx + 1];
        downscaledData[dstIdx + 2] = frame.data[srcIdx + 2];
        downscaledData[dstIdx + 3] = frame.data[srcIdx + 3];
      }
    }

    return {
      id: frame.id,
      timestamp: frame.timestamp,
      data: downscaledData,
      width: targetW,
      height: targetH,
      isDownscaled: true
    };
  }

  private recordFrameTimestamp(now: number): void {
    this.frameTimestamps.push(now);
    const windowStart = now - 5000;
    while (this.frameTimestamps.length > 0 && this.frameTimestamps[0] < windowStart) {
      this.frameTimestamps.shift();
    }

    if (this.frameTimestamps.length >= 2) {
      const durationSec = (this.frameTimestamps[this.frameTimestamps.length - 1] - this.frameTimestamps[0]) / 1000;
      if (durationSec > 0) {
        this.measuredFps = Math.round((this.frameTimestamps.length / durationSec) * 10) / 10;
        // Dynamically adjust capacity to 5s of measured FPS
        this.ringBufferCapacity = Math.max(10, Math.round(this.measuredFps * 5));
      }
    }
  }

  public getMeasuredFPS(): number {
    return this.measuredFps;
  }

  public isLowFPS(): boolean {
    return this.measuredFps < this.minFps && this.frameTimestamps.length >= 10;
  }

  /**
   * Maintains exact 5-second circular ring buffer (Section 61, 62)
   */
  public pushToRingBuffer(frame: FrameBufferItem): void {
    const itemToPush = frame.isDownscaled ? frame : this.downscaleForPlayback(frame);
    this.ringBuffer.push(itemToPush);
    while (this.ringBuffer.length > this.ringBufferCapacity) {
      this.ringBuffer.shift();
    }
  }

  /**
   * Retrieves the 5-second playback window
   */
  public getPlaybackBuffer(): FrameBufferItem[] {
    return [...this.ringBuffer];
  }

  public getRingBufferCapacity(): number {
    return this.ringBufferCapacity;
  }

  public stop(): void {
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach(t => t.stop());
      this.mediaStream = null;
    }
    if (this.videoElement) {
      this.videoElement.pause();
      this.videoElement.srcObject = null;
      this.videoElement = null;
    }
    this.isCapturing = false;
    this.ringBuffer = [];
    this.frameTimestamps = [];
  }
}

