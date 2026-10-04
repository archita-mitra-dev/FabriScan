import { BoundingBox, Point2D, DefectDetection } from "../types/index.js";

export interface TrackedDefect {
  trackId: number;
  classId: number;
  className: string;
  firstSeenTimestamp: number;
  lastSeenTimestamp: number;
  lastCentroid: Point2D;
  lastBBox: BoundingBox;
  lastAreaMm2: number;
  maxAreaMm2: number;
  hitCount: number;
  consecutiveMisses: number;
}

export class TrackingModule {
  private activeTracks: TrackedDefect[] = [];
  private nextTrackId = 1;
  private maxDistancePx: number;
  private maxMisses: number;

  constructor(maxDistancePx = 50, maxMisses = 5) {
    this.maxDistancePx = maxDistancePx;
    this.maxMisses = maxMisses;
  }

  /**
   * Associates defect detections across consecutive frames to prevent duplicate counting (Section 100)
   */
  public update(defects: DefectDetection[], timestamp: number): TrackedDefect[] {
    const matchedTrackIds = new Set<number>();

    for (const defect of defects) {
      let bestDist = Infinity;
      let bestTrack: TrackedDefect | null = null;

      for (const track of this.activeTracks) {
        if (track.className !== defect.className || matchedTrackIds.has(track.trackId)) {
          continue;
        }

        const dx = track.lastCentroid.x - defect.centroid.x;
        const dy = track.lastCentroid.y - defect.centroid.y;
        const dist = Math.sqrt(dx * dx + dy * dy);

        if (dist < this.maxDistancePx && dist < bestDist) {
          bestDist = dist;
          bestTrack = track;
        }
      }

      if (bestTrack) {
        // Update matched track
        bestTrack.lastSeenTimestamp = timestamp;
        bestTrack.lastCentroid = defect.centroid;
        bestTrack.lastBBox = defect.bbox;
        bestTrack.lastAreaMm2 = defect.areaMm2;
        bestTrack.maxAreaMm2 = Math.max(bestTrack.maxAreaMm2, defect.areaMm2);
        bestTrack.hitCount++;
        bestTrack.consecutiveMisses = 0;
        matchedTrackIds.add(bestTrack.trackId);
      } else {
        // Create new defect track
        const newTrack: TrackedDefect = {
          trackId: this.nextTrackId++,
          classId: defect.classId,
          className: defect.className,
          firstSeenTimestamp: timestamp,
          lastSeenTimestamp: timestamp,
          lastCentroid: defect.centroid,
          lastBBox: defect.bbox,
          lastAreaMm2: defect.areaMm2,
          maxAreaMm2: defect.areaMm2,
          hitCount: 1,
          consecutiveMisses: 0
        };
        this.activeTracks.push(newTrack);
        matchedTrackIds.add(newTrack.trackId);
      }
    }

    // Age unmatched tracks and clean up stale ones
    for (const track of this.activeTracks) {
      if (!matchedTrackIds.has(track.trackId)) {
        track.consecutiveMisses++;
      }
    }

    this.activeTracks = this.activeTracks.filter(t => t.consecutiveMisses <= this.maxMisses);
    return [...this.activeTracks];
  }

  public getActiveTracks(): TrackedDefect[] {
    return [...this.activeTracks];
  }

  public reset(): void {
    this.activeTracks = [];
    this.nextTrackId = 1;
  }
}
