import { BoundingBox, Point2D, PreprocessingMetadata } from "../types/index.js";

export class SegmentationModule {
  private maskThreshold: number;
  private protoWidth = 160;
  private protoHeight = 160;

  constructor(maskThreshold = 0.50) {
    this.maskThreshold = maskThreshold;
  }

  public setMaskThreshold(threshold: number) {
    this.maskThreshold = threshold;
  }

  /**
   * Reconstruct binary mask: M = sigmoid(C * P)
   * C = mask coefficients [32]
   * P = prototype masks [32 x 160 x 160]
   */
  public reconstructMask(
    maskCoeffs: Float32Array,
    protoMasks: Float32Array,
    numProtos = 32,
    protoH = 160,
    protoW = 160
  ): Float32Array {
    const protoArea = protoH * protoW;
    const reconstructed = new Float32Array(protoArea);

    // Matrix vector product: dot(coeffs, prototypes)
    for (let i = 0; i < protoArea; i++) {
      let sum = 0;
      for (let p = 0; p < numProtos; p++) {
        sum += maskCoeffs[p] * protoMasks[p * protoArea + i];
      }
      // Sigmoid activation
      reconstructed[i] = 1.0 / (1.0 + Math.exp(-sum));
    }

    return reconstructed;
  }

  /**
   * Crop, threshold, remove letterbox padding and upscale mask to original camera frame coordinates
   */
  public processMaskToOriginal(
    protoMask: Float32Array,
    bbox640: BoundingBox,
    meta: PreprocessingMetadata,
    protoW = 160,
    protoH = 160
  ): { mask: Uint8Array; width: number; height: number; contour: Point2D[] } {
    const origW = meta.originalWidth;
    const origH = meta.originalHeight;
    const binaryMask = new Uint8Array(origW * origH);

    // Bounding box in 640 space mapped to proto space (160x160)
    const protoScaleX = protoW / 640.0;
    const protoScaleY = protoH / 640.0;

    const cropX1 = Math.max(0, Math.floor(bbox640.x * protoScaleX));
    const cropY1 = Math.max(0, Math.floor(bbox640.y * protoScaleY));
    const cropX2 = Math.min(protoW, Math.ceil((bbox640.x + bbox640.width) * protoScaleX));
    const cropY2 = Math.min(protoH, Math.ceil((bbox640.y + bbox640.height) * protoScaleY));

    // Threshold & project into original coordinates
    for (let py = cropY1; py < cropY2; py++) {
      // Proto y -> 640 space y -> unpadded original y
      const y640 = py / protoScaleY;
      const origY = Math.floor((y640 - meta.padY) / meta.scale);
      if (origY < 0 || origY >= origH) continue;

      for (let px = cropX1; px < cropX2; px++) {
        const prob = protoMask[py * protoW + px];
        if (prob > this.maskThreshold) {
          const x640 = px / protoScaleX;
          const origX = Math.floor((x640 - meta.padX) / meta.scale);
          if (origX >= 0 && origX < origW) {
            binaryMask[origY * origW + origX] = 1;
          }
        }
      }
    }

    const contour = this.extractContour(binaryMask, origW, origH, bbox640, meta);

    return {
      mask: binaryMask,
      width: origW,
      height: origH,
      contour
    };
  }

  /**
   * Extract boundary contour points for visual overlay
   */
  public extractContour(
    mask: Uint8Array,
    width: number,
    height: number,
    bbox640: BoundingBox,
    meta: PreprocessingMetadata
  ): Point2D[] {
    const contour: Point2D[] = [];
    const minX = Math.max(0, Math.floor((bbox640.x - meta.padX) / meta.scale));
    const minY = Math.max(0, Math.floor((bbox640.y - meta.padY) / meta.scale));
    const maxX = Math.min(width - 1, Math.ceil((bbox640.x + bbox640.width - meta.padX) / meta.scale));
    const maxY = Math.min(height - 1, Math.ceil((bbox640.y + bbox640.height - meta.padY) / meta.scale));

    const step = Math.max(1, Math.floor((maxX - minX) / 40));

    for (let y = minY; y <= maxY; y += step) {
      for (let x = minX; x <= maxX; x += step) {
        if (mask[y * width + x] === 1) {
          // Check if boundary pixel
          const isEdge =
            x === 0 || x === width - 1 || y === 0 || y === height - 1 ||
            mask[y * width + (x - 1)] === 0 ||
            mask[y * width + (x + 1)] === 0 ||
            mask[(y - 1) * width + x] === 0 ||
            mask[(y + 1) * width + x] === 0;

          if (isEdge) {
            contour.push({ x, y });
          }
        }
      }
    }

    return contour;
  }
}
