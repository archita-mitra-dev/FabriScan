import { BoundingBox, Point2D, PreprocessingMetadata } from "../types/index.js";

export class SegmentationModule {
  private maskThreshold: number;

  constructor(maskThreshold = 0.50) {
    this.maskThreshold = maskThreshold;
  }

  public setMaskThreshold(threshold: number) {
    this.maskThreshold = threshold;
  }

  public getMaskThreshold(): number {
    return this.maskThreshold;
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
   * Inverse-mapping bilinear interpolation:
   * Maps each original frame pixel (x, y) inside restored bbox to (x640, y640),
   * then to prototype coordinates (protoX, protoY), bilinearly samples prototype map,
   * thresholds at maskThreshold, and discards letterbox padding.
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

    // Restored bounding box in original image space
    const minOrigX = Math.max(0, Math.floor((bbox640.x - meta.padX) / meta.scale));
    const maxOrigX = Math.min(origW, Math.ceil((bbox640.x + bbox640.width - meta.padX) / meta.scale));
    const minOrigY = Math.max(0, Math.floor((bbox640.y - meta.padY) / meta.scale));
    const maxOrigY = Math.min(origH, Math.ceil((bbox640.y + bbox640.height - meta.padY) / meta.scale));

    const protoScaleX = protoW / 640.0;
    const protoScaleY = protoH / 640.0;

    const valid640MinX = meta.padX;
    const valid640MaxX = 640 - meta.padX;
    const valid640MinY = meta.padY;
    const valid640MaxY = 640 - meta.padY;

    // Inverse mapping: iterate over original image coordinates
    for (let y = minOrigY; y < maxOrigY; y++) {
      const y640 = y * meta.scale + meta.padY;
      if (y640 < valid640MinY || y640 >= valid640MaxY) continue;

      const protoY = y640 * protoScaleY;
      const py0 = Math.floor(protoY);
      const py1 = Math.min(protoH - 1, py0 + 1);
      const clampedPy0 = Math.max(0, Math.min(protoH - 1, py0));
      const wy = protoY - py0;

      const row0Offset = clampedPy0 * protoW;
      const row1Offset = py1 * protoW;

      for (let x = minOrigX; x < maxOrigX; x++) {
        const x640 = x * meta.scale + meta.padX;
        if (x640 < valid640MinX || x640 >= valid640MaxX) continue;

        const protoX = x640 * protoScaleX;
        const px0 = Math.floor(protoX);
        const px1 = Math.min(protoW - 1, px0 + 1);
        const clampedPx0 = Math.max(0, Math.min(protoW - 1, px0));
        const wx = protoX - px0;

        // Bilinear interpolation
        const v00 = protoMask[row0Offset + clampedPx0];
        const v10 = protoMask[row0Offset + px1];
        const v01 = protoMask[row1Offset + clampedPx0];
        const v11 = protoMask[row1Offset + px1];

        const prob =
          (1.0 - wx) * (1.0 - wy) * v00 +
          wx * (1.0 - wy) * v10 +
          (1.0 - wx) * wy * v01 +
          wx * wy * v11;

        if (prob > this.maskThreshold) {
          binaryMask[y * origW + x] = 1;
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
   * Extract ordered boundary contour using Moore-Neighbor boundary tracing algorithm
   */
  public extractContour(
    mask: Uint8Array,
    width: number,
    height: number,
    bbox640: BoundingBox,
    meta: PreprocessingMetadata
  ): Point2D[] {
    const minX = Math.max(0, Math.floor((bbox640.x - meta.padX) / meta.scale));
    const minY = Math.max(0, Math.floor((bbox640.y - meta.padY) / meta.scale));
    const maxX = Math.min(width - 1, Math.ceil((bbox640.x + bbox640.width - meta.padX) / meta.scale));
    const maxY = Math.min(height - 1, Math.ceil((bbox640.y + bbox640.height - meta.padY) / meta.scale));

    // Find start pixel for boundary tracing
    let startPoint: Point2D | null = null;
    for (let y = minY; y <= maxY && !startPoint; y++) {
      for (let x = minX; x <= maxX; x++) {
        if (mask[y * width + x] === 1) {
          startPoint = { x, y };
          break;
        }
      }
    }

    if (!startPoint) {
      return [];
    }

    // Moore-Neighbor tracing: 8-neighborhood directions (clockwise starting from North)
    // dx, dy offsets for index 0..7: N, NE, E, SE, S, SW, W, NW
    const dx = [0, 1, 1, 1, 0, -1, -1, -1];
    const dy = [-1, -1, 0, 1, 1, 1, 0, -1];

    const contour: Point2D[] = [];
    const visited = new Set<string>();

    let currX = startPoint.x;
    let currY = startPoint.y;
    // Enter from West (direction 6) -> backtrack direction is (6 + 4) % 8 = 2
    let backtrackDir = 6;
    const maxSteps = Math.max(1000, (maxX - minX + maxY - minY) * 8);
    let steps = 0;

    contour.push({ x: currX, y: currY });
    visited.add(`${currX},${currY}`);

    while (steps < maxSteps) {
      steps++;
      // Search clockwise starting from (backtrackDir + 1) % 8
      let foundNext = false;
      let nextDir = -1;

      for (let i = 0; i < 8; i++) {
        const dir = (backtrackDir + 1 + i) % 8;
        const nx = currX + dx[dir];
        const ny = currY + dy[dir];

        if (nx >= 0 && nx < width && ny >= 0 && ny < height) {
          if (mask[ny * width + nx] === 1) {
            currX = nx;
            currY = ny;
            nextDir = dir;
            foundNext = true;
            break;
          }
        }
      }

      if (!foundNext) {
        break;
      }

      // Check if closed loop reached
      if (currX === startPoint.x && currY === startPoint.y && contour.length > 2) {
        break;
      }

      contour.push({ x: currX, y: currY });
      visited.add(`${currX},${currY}`);
      // Update backtrack direction to opposite of the direction entered from
      backtrackDir = (nextDir + 4) % 8;
    }

    // If tracing found too few points (e.g. isolated disjoint pixels), collect boundary edge pixels
    if (contour.length < 3) {
      const boundaryPoints: Point2D[] = [];
      for (let y = minY; y <= maxY; y++) {
        for (let x = minX; x <= maxX; x++) {
          if (mask[y * width + x] === 1) {
            const isEdge =
              x === 0 || x === width - 1 || y === 0 || y === height - 1 ||
              mask[y * width + (x - 1)] === 0 ||
              mask[y * width + (x + 1)] === 0 ||
              mask[(y - 1) * width + x] === 0 ||
              mask[(y + 1) * width + x] === 0;

            if (isEdge) {
              boundaryPoints.push({ x, y });
            }
          }
        }
      }
      return boundaryPoints.length > 0 ? boundaryPoints : contour;
    }

    return contour;
  }
}

