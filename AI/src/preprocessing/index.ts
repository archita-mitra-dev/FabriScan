import { PreprocessingMetadata, ImageQualityMetrics } from "../types/index.js";

export class Preprocessor {
  private targetSize: number;

  constructor(targetSize = 640) {
    this.targetSize = targetSize;
  }

  /**
   * Validates frame quality against blur, extreme darkness/brightness, or degradation
   */
  public validateFrame(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number,
    lastFrameFingerprint?: number
  ): ImageQualityMetrics {
    if (!imageData || width <= 0 || height <= 0 || imageData.length < width * height * 4) {
      return {
        isValid: false,
        brightness: 0,
        contrast: 0,
        blurScore: 0,
        isFrozen: false,
        isBlurry: true,
        reason: "CAMERA_FRAME_INVALID"
      };
    }

    let sum = 0;
    let sumSq = 0;
    const numPixels = width * height;
    let hash = 0;

    // Fast sub-sampling for metrics & fingerprint
    const step = 4; // Sample every 4th pixel for high performance
    let sampleCount = 0;

    for (let i = 0; i < numPixels; i += step) {
      const idx = i * 4;
      const r = imageData[idx];
      const g = imageData[idx + 1];
      const b = imageData[idx + 2];
      // Luminance (Rec. 601)
      const lum = 0.299 * r + 0.587 * g + 0.114 * b;
      sum += lum;
      sumSq += lum * lum;
      hash = (hash * 31 + ((r << 16) | (g << 8) | b)) | 0;
      sampleCount++;
    }

    const mean = sum / sampleCount;
    const variance = (sumSq / sampleCount) - (mean * mean);
    const contrast = Math.sqrt(Math.max(0, variance));

    // Calculate Variance of Laplacian for blur estimation on a grid sample
    const blurScore = this.calculateLaplacianVariance(imageData, width, height);

    const isFrozen = lastFrameFingerprint !== undefined && lastFrameFingerprint === hash;
    const isTooDark = mean < 10;
    const isOverExposed = mean > 245;
    const isBlurry = blurScore < 15.0; // Calibrated minimum sharpness threshold

    const isValid = !isFrozen && !isTooDark && !isOverExposed && contrast > 5;
    let reason: string | undefined;

    if (isFrozen) reason = "CAMERA_FRAME_FROZEN";
    else if (isTooDark || isOverExposed) reason = "CAMERA_EXPOSURE_INVALID";
    else if (contrast <= 5) reason = "LOW_IMAGE_CONTRAST";
    else if (isBlurry) reason = "LOW_IMAGE_QUALITY_BLUR";

    return {
      isValid,
      brightness: mean,
      contrast,
      blurScore,
      isFrozen,
      isBlurry,
      reason
    };
  }

  /**
   * Variance of Laplacian calculation for blur detection
   */
  private calculateLaplacianVariance(
    imageData: Uint8ClampedArray | Uint8Array,
    width: number,
    height: number
  ): number {
    // 3x3 Laplacian kernel: [[0, 1, 0], [1, -4, 1], [0, 1, 0]]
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
    return (lapSumSq / count) - (mean * mean);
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
   */
  public process(
    imageData: Uint8ClampedArray | Uint8Array,
    origW: number,
    origH: number,
    meta: PreprocessingMetadata
  ): Float32Array {
    const tensorSize = this.targetSize * this.targetSize;
    const planarTensor = new Float32Array(3 * tensorSize); // CHW format: [R-plane, G-plane, B-plane]
    const rOffset = 0;
    const gOffset = tensorSize;
    const bOffset = 2 * tensorSize;

    // Fill with letterbox padding color (default 114/255 for standard YOLOv8)
    const padVal = 114.0 / 255.0;
    planarTensor.fill(padVal);

    const scaledW = Math.round(origW * meta.scale);
    const scaledH = Math.round(origH * meta.scale);
    const startX = Math.floor(meta.padX);
    const startY = Math.floor(meta.padY);

    // Bilinear or nearest-neighbor resize mapping into letterboxed canvas
    for (let ty = 0; ty < scaledH; ty++) {
      const srcY = Math.min(Math.floor(ty / meta.scale), origH - 1);
      const dstY = startY + ty;
      if (dstY >= this.targetSize) continue;

      for (let tx = 0; tx < scaledW; tx++) {
        const srcX = Math.min(Math.floor(tx / meta.scale), origW - 1);
        const dstX = startX + tx;
        if (dstX >= this.targetSize) continue;

        const srcIdx = (srcY * origW + srcX) * 4;
        const dstIdx = dstY * this.targetSize + dstX;

        // Normalization: [0, 255] -> [0.0, 1.0]
        planarTensor[rOffset + dstIdx] = imageData[srcIdx] / 255.0;
        planarTensor[gOffset + dstIdx] = imageData[srcIdx + 1] / 255.0;
        planarTensor[bOffset + dstIdx] = imageData[srcIdx + 2] / 255.0;
      }
    }

    return planarTensor;
  }
}
