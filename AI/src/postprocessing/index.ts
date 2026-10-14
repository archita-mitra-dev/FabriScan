import {
  BoundingBox,
  DefectDetection,
  DefectClassName,
  PreprocessingMetadata,
  SeverityLevel
} from "../types/index.js";
import { DEFECT_CLASSES } from "../config/index.js";

export interface RawDetection {
  bbox: BoundingBox;
  classId: number;
  className: DefectClassName;
  confidence: number;
  maskCoeffs: Float32Array; // 32 mask coefficients
}

export class Postprocessor {
  private confidenceThreshold: number;
  private iouThreshold: number;

  constructor(confidenceThreshold = 0.40, iouThreshold = 0.45) {
    this.confidenceThreshold = confidenceThreshold;
    this.iouThreshold = iouThreshold;
  }

  public setThresholds(confThresh: number, iouThresh: number) {
    this.confidenceThreshold = confThresh;
    this.iouThreshold = iouThresh;
  }

  /**
   * Decode YOLOv8-Seg raw output tensor:
   * Output shape: [1, 4 + num_classes + 32, 8400] = [1, 42, 8400] (for 6 classes: 4 box + 6 classes + 32 mask coeffs)
   * or [1, 8400, 42] depending on transpose.
   */
  public decode(
    output0: Float32Array,
    numClasses = 6,
    numProtos = 32,
    numAnchors = 8400
  ): RawDetection[] {
    const rawDetections: RawDetection[] = [];
    const numChannels = 4 + numClasses + numProtos; // 4 + 6 + 32 = 42

    // Check layout: whether [42, 8400] or [8400, 42]
    const isTransposed = output0.length === numChannels * numAnchors;

    for (let anchorIdx = 0; anchorIdx < numAnchors; anchorIdx++) {
      // Find highest class confidence
      let maxScore = -1;
      let bestClassId = -1;

      for (let c = 0; c < numClasses; c++) {
        const score = isTransposed
          ? output0[(4 + c) * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + (4 + c)];

        if (score > maxScore) {
          maxScore = score;
          bestClassId = c;
        }
      }

      if (maxScore >= this.confidenceThreshold) {
        // Extract center_x, center_y, width, height (in 640x640 space)
        const cx = isTransposed
          ? output0[0 * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + 0];
        const cy = isTransposed
          ? output0[1 * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + 1];
        const w = isTransposed
          ? output0[2 * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + 2];
        const h = isTransposed
          ? output0[3 * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + 3];

        const x = cx - w / 2;
        const y = cy - h / 2;

        // Extract 32 mask coefficients
        const maskCoeffs = new Float32Array(numProtos);
        const coeffOffset = 4 + numClasses;
        for (let p = 0; p < numProtos; p++) {
          maskCoeffs[p] = isTransposed
            ? output0[(coeffOffset + p) * numAnchors + anchorIdx]
            : output0[anchorIdx * numChannels + (coeffOffset + p)];
        }

        const className = DEFECT_CLASSES[bestClassId] || "scratches";

        rawDetections.push({
          bbox: { x, y, width: w, height: h },
          classId: bestClassId,
          className,
          confidence: maxScore,
          maskCoeffs
        });
      }
    }

    return rawDetections;
  }

  public getClosestCandidate(
    output0: Float32Array,
    numClasses = 6,
    numProtos = 32,
    numAnchors = 8400
  ): { classId: number; className: DefectClassName; confidence: number } | undefined {
    const numChannels = 4 + numClasses + numProtos;
    const isTransposed = output0.length === numChannels * numAnchors;
    let bestScore = 0;
    let bestClassId = -1;

    for (let anchorIdx = 0; anchorIdx < numAnchors; anchorIdx++) {
      for (let classId = 0; classId < numClasses; classId++) {
        const score = isTransposed
          ? output0[(4 + classId) * numAnchors + anchorIdx]
          : output0[anchorIdx * numChannels + (4 + classId)];

        if (Number.isFinite(score) && score > bestScore) {
          bestScore = score;
          bestClassId = classId;
        }
      }
    }

    const className = DEFECT_CLASSES[bestClassId];
    return className
      ? { classId: bestClassId, className, confidence: bestScore }
      : undefined;
  }

  /**
   * Apply Non-Maximum Suppression (NMS) to suppress overlapping bounding boxes
   */
  public applyNMS(detections: RawDetection[]): RawDetection[] {
    if (detections.length === 0) return [];

    // Sort descending by confidence
    const sorted = [...detections].sort((a, b) => b.confidence - a.confidence);
    const selected: RawDetection[] = [];
    const suppressed = new Uint8Array(sorted.length);

    for (let i = 0; i < sorted.length; i++) {
      if (suppressed[i]) continue;
      const current = sorted[i];
      selected.push(current);

      for (let j = i + 1; j < sorted.length; j++) {
        if (suppressed[j]) continue;
        const next = sorted[j];

        // Class-specific NMS or global NMS (same class check)
        if (current.classId === next.classId) {
          const iou = this.calculateIoU(current.bbox, next.bbox);
          if (iou > this.iouThreshold) {
            suppressed[j] = 1;
          }
        }
      }
    }

    return selected;
  }

  /**
   * Intersection over Union calculation between two BoundingBoxes
   */
  public calculateIoU(boxA: BoundingBox, boxB: BoundingBox): number {
    const xA = Math.max(boxA.x, boxB.x);
    const yA = Math.max(boxA.y, boxB.y);
    const xB = Math.min(boxA.x + boxA.width, boxB.x + boxB.width);
    const yB = Math.min(boxA.y + boxA.height, boxB.y + boxB.height);

    const interW = Math.max(0, xB - xA);
    const interH = Math.max(0, yB - yA);
    const intersection = interW * interH;

    const areaA = boxA.width * boxA.height;
    const areaB = boxB.width * boxB.height;
    const union = areaA + areaB - intersection;

    if (union <= 0) return 0;
    return intersection / union;
  }

  /**
   * Map 640x640 letterboxed coordinates back to original image space
   */
  public restoreCoordinates(
    bbox: BoundingBox,
    meta: PreprocessingMetadata
  ): BoundingBox {
    const x = (bbox.x - meta.padX) / meta.scale;
    const y = (bbox.y - meta.padY) / meta.scale;
    const width = bbox.width / meta.scale;
    const height = bbox.height / meta.scale;

    return {
      x: Math.max(0, Math.min(meta.originalWidth, x)),
      y: Math.max(0, Math.min(meta.originalHeight, y)),
      width: Math.min(meta.originalWidth, width),
      height: Math.min(meta.originalHeight, height)
    };
  }
}
