import { Point2D, BoundingBox } from "../types/index.js";

export interface GeometryMetrics {
  areaPixels: number;
  areaMm2: number;
  centroid: Point2D;
  aspectRatio: number;
  orientation: number; // in degrees [-90, 90] or [0, 180]
}

export class QuantificationModule {
  /**
   * Calculate physical surface area in mm2 from positive mask pixels:
   * area_mm2 = area_pixels / (K * K)
   */
  public calculateAreaMm2(areaPixels: number, pixelsPerMm: number): number {
    if (pixelsPerMm <= 0 || areaPixels <= 0) return 0;
    const kSquared = pixelsPerMm * pixelsPerMm;
    const area = areaPixels / kSquared;
    return Math.round(area * 100) / 100; // 2 decimal precision
  }

  /**
   * Count positive pixels in the binary mask within bounding box ROI
   */
  public countMaskPixels(
    mask: Uint8Array,
    width: number,
    height: number,
    bbox?: BoundingBox
  ): number {
    if (!bbox) {
      let count = 0;
      for (let i = 0; i < mask.length; i++) {
        if (mask[i] === 1) count++;
      }
      return count;
    }

    let count = 0;
    const minX = Math.max(0, Math.floor(bbox.x));
    const minY = Math.max(0, Math.floor(bbox.y));
    const maxX = Math.min(width, Math.ceil(bbox.x + bbox.width));
    const maxY = Math.min(height, Math.ceil(bbox.y + bbox.height));

    for (let y = minY; y < maxY; y++) {
      for (let x = minX; x < maxX; x++) {
        if (mask[y * width + x] === 1) {
          count++;
        }
      }
    }
    return count;
  }

  /**
   * Calculate centroid, aspect ratio and orientation (PCA angle via 2nd-order central moments)
   * No fallback to bounding box area if mask is empty.
   */
  public calculateGeometry(
    mask: Uint8Array,
    width: number,
    height: number,
    bbox: BoundingBox,
    pixelsPerMm: number
  ): GeometryMetrics {
    let sumX = 0;
    let sumY = 0;
    let count = 0;

    const minX = Math.max(0, Math.floor(bbox.x));
    const minY = Math.max(0, Math.floor(bbox.y));
    const maxX = Math.min(width, Math.ceil(bbox.x + bbox.width));
    const maxY = Math.min(height, Math.ceil(bbox.y + bbox.height));

    for (let y = minY; y < maxY; y++) {
      for (let x = minX; x < maxX; x++) {
        if (mask[y * width + x] === 1) {
          sumX += x;
          sumY += y;
          count++;
        }
      }
    }

    if (count === 0) {
      return {
        areaPixels: 0,
        areaMm2: 0,
        centroid: {
          x: Math.round(bbox.x + bbox.width / 2),
          y: Math.round(bbox.y + bbox.height / 2)
        },
        aspectRatio: bbox.height > 0 ? Math.round((bbox.width / bbox.height) * 100) / 100 : 1,
        orientation: 0
      };
    }

    const meanX = sumX / count;
    const meanY = sumY / count;
    const centroid: Point2D = {
      x: Math.round(meanX),
      y: Math.round(meanY)
    };

    // Calculate second-order central moments: mu20, mu02, mu11
    let mu20 = 0;
    let mu02 = 0;
    let mu11 = 0;

    for (let y = minY; y < maxY; y++) {
      for (let x = minX; x < maxX; x++) {
        if (mask[y * width + x] === 1) {
          const dx = x - meanX;
          const dy = y - meanY;
          mu20 += dx * dx;
          mu02 += dy * dy;
          mu11 += dx * dy;
        }
      }
    }

    mu20 /= count;
    mu02 /= count;
    mu11 /= count;

    // Orientation from PCA / inertia tensor: theta = 0.5 * atan2(2 * mu11, mu20 - mu02)
    const thetaRad = 0.5 * Math.atan2(2 * mu11, mu20 - mu02);
    let orientationDeg = Math.round((thetaRad * 180 / Math.PI) * 10) / 10;
    if (orientationDeg < 0) {
      orientationDeg += 180;
    }

    const areaPixels = count;
    const areaMm2 = this.calculateAreaMm2(areaPixels, pixelsPerMm);
    const aspectRatio = bbox.height > 0 ? Math.round((bbox.width / bbox.height) * 100) / 100 : 1;

    return {
      areaPixels,
      areaMm2,
      centroid,
      aspectRatio,
      orientation: orientationDeg
    };
  }
}

