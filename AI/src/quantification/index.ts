import { Point2D, BoundingBox } from "../types/index.js";

export interface GeometryMetrics {
  areaPixels: number;
  areaMm2: number;
  centroid: Point2D;
  aspectRatio: number;
  orientation: number; // in degrees
}

export class QuantificationModule {
  /**
   * Calculate physical surface area in mm2 from positive mask pixels:
   * area_mm2 = area_pixels / (K * K)
   */
  public calculateAreaMm2(areaPixels: number, pixelsPerMm: number): number {
    if (pixelsPerMm <= 0) return 0;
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
   * Calculate centroid, aspect ratio and orientation of the defect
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

    // Fallback to bounding box center if mask is empty
    const centroid: Point2D = count > 0
      ? { x: Math.round(sumX / count), y: Math.round(sumY / count) }
      : { x: Math.round(bbox.x + bbox.width / 2), y: Math.round(bbox.y + bbox.height / 2) };

    const areaPixels = count > 0 ? count : Math.round(bbox.width * bbox.height);
    const areaMm2 = this.calculateAreaMm2(areaPixels, pixelsPerMm);
    const aspectRatio = bbox.height > 0 ? Math.round((bbox.width / bbox.height) * 100) / 100 : 1;

    // Approximate orientation angle (degrees)
    const orientation = bbox.width >= bbox.height ? 0 : 90;

    return {
      areaPixels,
      areaMm2,
      centroid,
      aspectRatio,
      orientation
    };
  }
}
