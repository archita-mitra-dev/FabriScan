import { CameraConfig, ImageQualityMetrics } from "../types/index.js";

export interface FrameBufferItem {
  id: number;
  timestamp: number;
  data: Uint8ClampedArray | Uint8Array;
  width: number;
  height: number;
  blob?: Blob;
}

export class CameraModule {
  private mediaStream: MediaStream | null = null;
  private videoElement: HTMLVideoElement | null = null;
  private canvasElement: HTMLCanvasElement | null = null;
  private canvasCtx: CanvasRenderingContext2D | null = null;
  private config: CameraConfig;

  // 5-second ring buffer (Section 61)
  private ringBuffer: FrameBufferItem[] = [];
  private ringBufferCapacity: number;
  private isCapturing = false;
  private frameSeq = 0;
  private lastCapturedTimestamp = 0;

  constructor(config?: Partial<CameraConfig>) {
    this.config = {
      cameraId: config?.cameraId || "CAM-01",
      resolution: config?.resolution || [1280, 720],
      fps: config?.fps || 30,
      pixelsPerMm: config?.pixelsPerMm || 12.42,
      confidenceThreshold: config?.confidenceThreshold || 0.40,
      iouThreshold: config?.iouThreshold || 0.45
    };

    // Capacity = 5 seconds * FPS (Section 61)
    this.ringBufferCapacity = this.config.fps * 5;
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
   * Captures latest frame from camera stream into memory ring buffer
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
    const item: FrameBufferItem = {
      id: this.frameSeq,
      timestamp: now,
      data: imgData.data,
      width: w,
      height: h
    };

    // Push into ring buffer with bounded capacity
    this.pushToRingBuffer(item);
    this.lastCapturedTimestamp = now;
    return item;
  }

  /**
   * Maintains exact 5-second circular ring buffer (Section 61, 62)
   */
  public pushToRingBuffer(frame: FrameBufferItem): void {
    this.ringBuffer.push(frame);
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
  }
}
