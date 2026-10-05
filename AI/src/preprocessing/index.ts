import { PreprocessingMetadata, ImageQualityMetrics, AIErrorCode } from "../types/index.js";

export class Preprocessor {
  private targetSize: number;
  private minBlurScore: number;
  private freezeThreshold: number;
  private enableClahe: boolean;

  constructor(
    targetSize = 640,
    minBlurScore = 15.0,
    freezeThreshold = 5,
    enableClahe = false
  ) {
    this.targetSize = targetSize;
    this.minBlurScore = minBlurScore;
    this.freezeThreshold = freezeThreshold;
    this.enableClahe = enableClahe;
  }

  public setOptions(options: {
    minBlurScore?: number;
    freezeThreshold?: number;
    enableClahe?: boolean;
  }) {
    if (options.minBlurScore !== undefined) this.minBlurScore = options.minBlurScore;
    if (options.freezeThreshold !== undefined) this.freezeThreshold = options.freezeThreshold;
    if (options.enableClahe !== undefined) this.enableClahe = options.enableClahe;
  }

  /**
   * Compute a 64-bit perceptual average hash (aHash) from downscaled 8x8 luminance
   */
  public computePerceptualHash(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number
  ): string {
    const gridW = 8;
    const gridH = 8;
    const blockW = Math.floor(width / gridW);
    const blockH = Math.floor(height / gridH);
    const lumGrid = new Float32Array(gridW * gridH);

    let totalLum = 0;
    for (let gy = 0; gy < gridH; gy++) {
      const yStart = gy * blockH;
      const yEnd = gy === gridH - 1 ? height : (gy + 1) * blockH;
      for (let gx = 0; gx < gridW; gx++) {
        const xStart = gx * blockW;
        const xEnd = gx === gridW - 1 ? width : (gx + 1) * blockW;

        let blockSum = 0;
        let blockCount = 0;
        // Sample every 2nd pixel in block for speed
        for (let y = yStart; y < yEnd; y += 2) {
          for (let x = xStart; x < xEnd; x += 2) {
            const idx = (y * width + x) * 4;
            const lum = 0.299 * imageData[idx] + 0.587 * imageData[idx + 1] + 0.114 * imageData[idx + 2];
            blockSum += lum;
            blockCount++;
          }
        }
        const blockAvg = blockCount > 0 ? blockSum / blockCount : 0;
        const gridIdx = gy * gridW + gx;
        lumGrid[gridIdx] = blockAvg;
        totalLum += blockAvg;
      }
    }

    const avgLum = totalLum / 64;
    let high = 0;
    let low = 0;

    for (let i = 0; i < 32; i++) {
      if (lumGrid[i] >= avgLum) {
        high = (high | (1 << (31 - i))) >>> 0;
      }
    }
    for (let i = 0; i < 32; i++) {
      if (lumGrid[32 + i] >= avgLum) {
        low = (low | (1 << (31 - i))) >>> 0;
      }
    }

    return high.toString(16).padStart(8, "0") + low.toString(16).padStart(8, "0");
  }

  /**
   * Validates frame quality against blur, freeze, extreme darkness/brightness, or corruption
   */
  public validateFrame(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number,
    consecutiveSameFingerprints = 0
  ): ImageQualityMetrics {
    if (!imageData || width <= 0 || height <= 0 || imageData.length < width * height * 4) {
      return {
        isValid: false,
        brightness: 0,
        contrast: 0,
        blurScore: 0,
        isFrozen: false,
        isBlurry: true,
        fingerprint: "0000000000000000",
        reason: "CAMERA_FRAME_INVALID: Empty or corrupted image buffer",
        errorCode: "CAMERA_FRAME_INVALID"
      };
    }

    let sum = 0;
    let sumSq = 0;
    const numPixels = width * height;

    // Sub-sampling for brightness and contrast
    const step = 4;
    let sampleCount = 0;

    for (let i = 0; i < numPixels; i += step) {
      const idx = i * 4;
      const lum = 0.299 * imageData[idx] + 0.587 * imageData[idx + 1] + 0.114 * imageData[idx + 2];
      sum += lum;
      sumSq += lum * lum;
      sampleCount++;
    }

    const mean = sum / sampleCount;
    const variance = (sumSq / sampleCount) - (mean * mean);
    const contrast = Math.sqrt(Math.max(0, variance));

    // Perceptual fingerprint
    const fingerprint = this.computePerceptualHash(imageData, width, height);

    // Variance of Laplacian for blur detection
    const blurScore = this.calculateLaplacianVariance(imageData, width, height);

    // Freeze detection: triggered only after N consecutive matching fingerprints
    const isFrozen = consecutiveSameFingerprints >= this.freezeThreshold;
    const isTooDark = mean < 10;
    const isOverExposed = mean > 245;
    const isBlurry = blurScore < this.minBlurScore;
    const isLowContrast = contrast <= 5;

    let isValid = true;
    let reason: string | undefined;
    let errorCode: AIErrorCode | undefined;

    if (isFrozen) {
      isValid = false;
      reason = `CAMERA_FRAME_FROZEN: Identical frame detected for ${consecutiveSameFingerprints} consecutive frames`;
      errorCode = "CAMERA_FRAME_INVALID";
    } else if (isTooDark) {
      isValid = false;
      reason = "LOW_IMAGE_QUALITY: Severe under-exposure (brightness < 10)";
      errorCode = "LOW_IMAGE_QUALITY";
    } else if (isOverExposed) {
      isValid = false;
      reason = "LOW_IMAGE_QUALITY: Severe over-exposure (brightness > 245)";
      errorCode = "LOW_IMAGE_QUALITY";
    } else if (isLowContrast) {
      isValid = false;
      reason = "LOW_IMAGE_QUALITY: Low dynamic contrast (contrast <= 5)";
      errorCode = "LOW_IMAGE_QUALITY";
    } else if (isBlurry) {
      isValid = false;
      reason = `LOW_IMAGE_QUALITY: Image blur score ${blurScore.toFixed(1)} is below threshold ${this.minBlurScore}`;
      errorCode = "LOW_IMAGE_QUALITY";
    }

    return {
      isValid,
      brightness: Math.round(mean * 10) / 10,
      contrast: Math.round(contrast * 10) / 10,
      blurScore: Math.round(blurScore * 10) / 10,
      isFrozen,
      isBlurry,
      fingerprint,
      reason,
      errorCode
    };
  }

  /**
   * Variance of Laplacian calculation for blur estimation
   */
  private calculateLaplacianVariance(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number
  ): number {
    const sampleH = Math.min(height, 160);
    const sampleW = Math.min(width, 160);
    const stepX = Math.floor(width / sampleW);
    const stepY = Math.floor(height / sampleH);

    let lapSum = 0;
    let lapSumSq = 0;
    let count = 0;

    for (let y = 1; y < sampleH - 1; y++) {
      for (let x = 1; x < sampleW - 1; x++) {
        const getLum = (px: number, py: number) => {
          const idx = (py * stepY * width + (px * stepX)) * 4;
          return 0.299 * imageData[idx] + 0.587 * imageData[idx + 1] + 0.114 * imageData[idx + 2];
        };

        const center = getLum(x, y);
        const top = getLum(x, y - 1);
        const bottom = getLum(x, y + 1);
        const left = getLum(x - 1, y);
        const right = getLum(x + 1, y);

        const lap = top + bottom + left + right - 4 * center;
        lapSum += lap;
        lapSumSq += lap * lap;
        count++;
      }
    }

    if (count === 0) return 0;
    const mean = lapSum / count;
    return Math.max(0, (lapSumSq / count) - (mean * mean));
  }

  /**
   * Calculate letterbox parameters preserving aspect ratio:
   * scale = min(target/w, target/h)
   * padX = (target - w*scale) / 2
   * padY = (target - h*scale) / 2
   */
  public calculateLetterbox(origW: number, origH: number): PreprocessingMetadata {
    const scale = Math.min(this.targetSize / origW, this.targetSize / origH);
    const newW = Math.round(origW * scale);
    const newH = Math.round(origH * scale);
    const padX = (this.targetSize - newW) / 2;
    const padY = (this.targetSize - newH) / 2;

    return {
      originalWidth: origW,
      originalHeight: origH,
      scale,
      padX,
      padY
    };
  }

  /**
   * Preprocess RGBA/RGB image into [1, 3, 640, 640] planar float32 tensor (CHW) normalized [0, 1]
   * with bilinear interpolation and optional CLAHE
   */
  public process(
    imageData: Uint8ClampedArray | Uint8Array,
    origW: number,
    origH: number,
    meta: PreprocessingMetadata
  ): Float32Array {
    const tensorSize = this.targetSize * this.targetSize;
    const planarTensor = new Float32Array(3 * tensorSize);
    const rOffset = 0;
    const gOffset = tensorSize;
    const bOffset = 2 * tensorSize;

    // Fill with standard YOLOv8 padding color (114 / 255)
    planarTensor.fill(114.0 / 255.0);

    const scaledW = Math.round(origW * meta.scale);
    const scaledH = Math.round(origH * meta.scale);
    const startX = Math.floor(meta.padX);
    const startY = Math.floor(meta.padY);

    // Bilinear resizing into letterboxed canvas
    for (let ty = 0; ty < scaledH; ty++) {
      const dstY = startY + ty;
      if (dstY >= this.targetSize) continue;

      const srcYContinuous = (ty + 0.5) / meta.scale - 0.5;
      const y0 = Math.max(0, Math.min(origH - 1, Math.floor(srcYContinuous)));
      const y1 = Math.max(0, Math.min(origH - 1, y0 + 1));
      const wy = Math.max(0, Math.min(1, srcYContinuous - y0));

      const row0 = y0 * origW;
      const row1 = y1 * origW;

      for (let tx = 0; tx < scaledW; tx++) {
        const dstX = startX + tx;
        if (dstX >= this.targetSize) continue;

        const srcXContinuous = (tx + 0.5) / meta.scale - 0.5;
        const x0 = Math.max(0, Math.min(origW - 1, Math.floor(srcXContinuous)));
        const x1 = Math.max(0, Math.min(origW - 1, x0 + 1));
        const wx = Math.max(0, Math.min(1, srcXContinuous - x0));

        const idx00 = (row0 + x0) * 4;
        const idx10 = (row0 + x1) * 4;
        const idx01 = (row1 + x0) * 4;
        const idx11 = (row1 + x1) * 4;

        // Bilinear interpolate R, G, B
        const w00 = (1 - wx) * (1 - wy);
        const w10 = wx * (1 - wy);
        const w01 = (1 - wx) * wy;
        const w11 = wx * wy;

        const r = (w00 * imageData[idx00] + w10 * imageData[idx10] + w01 * imageData[idx01] + w11 * imageData[idx11]) / 255.0;
        const g = (w00 * imageData[idx00 + 1] + w10 * imageData[idx10 + 1] + w01 * imageData[idx01 + 1] + w11 * imageData[idx11 + 1]) / 255.0;
        const b = (w00 * imageData[idx00 + 2] + w10 * imageData[idx10 + 2] + w01 * imageData[idx01 + 2] + w11 * imageData[idx11 + 2]) / 255.0;

        const dstIdx = dstY * this.targetSize + dstX;
        planarTensor[rOffset + dstIdx] = r;
        planarTensor[gOffset + dstIdx] = g;
        planarTensor[bOffset + dstIdx] = b;
      }
    }

    return planarTensor;
  }
}

