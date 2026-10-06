import {
  InspectionResult,
  InspectionState,
  SeverityLevel,
  DefectClassName
} from "../types/index.js";
import { SeverityModule } from "./index.js";
import { TrackingModule, TrackedDefect } from "../tracking/index.js";

export interface UniquePanelDefect {
  trackId: number;
  classId: number;
  className: DefectClassName;
  maxAreaMm2: number;
  severity: SeverityLevel;
  hitCount: number;
  firstSeenTimestamp: number;
  lastSeenTimestamp: number;
}

export interface PanelInspectionSummary {
  panelId: string;
  inspectionState: InspectionState;
  rejected: boolean;
  overallSeverity: SeverityLevel;
  totalDefects: number;
  defects: UniquePanelDefect[];
  criticalDefectsCount: number;
  majorDefectsCount: number;
  minorDefectsCount: number;
  decisionReason: string;
  frameCount: number;
  durationMs: number;
}

/**
 * PanelInspection Aggregator (Spec Section 100-101):
 * Aggregates a sequence of inspection frames for a single physical steel panel/coil strip.
 * Defect tracking feeds the final decision: physical defects seen across several frames
 * are deduplicated and counted exactly ONCE using their maximum observed surface area.
 */
export class PanelInspectionAggregator {
  private panelId: string;
  private severityModule: SeverityModule;
  private majorDefectRejectCount: number;
  private frames: InspectionResult[] = [];
  private uniqueDefectsMap = new Map<number, UniquePanelDefect>();
  private startTime = 0;
  private endTime = 0;
  private hasUnavailableFrame = false;
  private unavailableReason?: string;

  constructor(panelId: string, majorDefectRejectCount = 3) {
    this.panelId = panelId;
    this.severityModule = new SeverityModule();
    this.majorDefectRejectCount = majorDefectRejectCount;
  }

  public addFrame(frameResult: InspectionResult, trackedDefects?: TrackedDefect[]): void {
    if (frameResult.inspectionState === "FRAME_SKIPPED") {
      return;
    }
    if (this.frames.length === 0) {
      this.startTime = frameResult.timestamp;
    }
    this.endTime = frameResult.timestamp;
    this.frames.push(frameResult);

    if (frameResult.inspectionState === "INSPECTION_UNAVAILABLE") {
      this.hasUnavailableFrame = true;
      this.unavailableReason = frameResult.metadata?.decisionReason || frameResult.metadata?.qualityStatus || "Frame inspection unavailable";
    }

    // If trackedDefects provided directly from tracking module
    if (trackedDefects) {
      for (const t of trackedDefects) {
        const sev = this.severityModule.classifySeverity(t.className as DefectClassName, t.maxAreaMm2);
        this.uniqueDefectsMap.set(t.trackId, {
          trackId: t.trackId,
          classId: t.classId,
          className: t.className as DefectClassName,
          maxAreaMm2: t.maxAreaMm2,
          severity: sev,
          hitCount: t.hitCount,
          firstSeenTimestamp: t.firstSeenTimestamp,
          lastSeenTimestamp: t.lastSeenTimestamp
        });
      }
    } else {
      // Fallback: collect defects from frame
      for (let idx = 0; idx < frameResult.defects.length; idx++) {
        const d = frameResult.defects[idx];
        const syntheticTrackId = idx + 1;
        const existing = this.uniqueDefectsMap.get(syntheticTrackId);
        const maxArea = existing ? Math.max(existing.maxAreaMm2, d.areaMm2) : d.areaMm2;
        const sev = this.severityModule.classifySeverity(d.className, maxArea);

        this.uniqueDefectsMap.set(syntheticTrackId, {
          trackId: syntheticTrackId,
          classId: d.classId,
          className: d.className,
          maxAreaMm2: maxArea,
          severity: sev,
          hitCount: (existing?.hitCount || 0) + 1,
          firstSeenTimestamp: existing?.firstSeenTimestamp || frameResult.timestamp,
          lastSeenTimestamp: frameResult.timestamp
        });
      }
    }
  }

  /**
   * Produces ONE deterministic panel-level decision rule (Section 43, 98-101)
   */
  public evaluatePanel(): PanelInspectionSummary {
    const defects = Array.from(this.uniqueDefectsMap.values());
    const durationMs = Math.max(0, this.endTime - this.startTime);

    // Fail-safe principle: if inspection was unavailable on any frame, panel is unavailable
    if (this.hasUnavailableFrame) {
      return {
        panelId: this.panelId,
        inspectionState: "INSPECTION_UNAVAILABLE",
        rejected: true,
        overallSeverity: "NONE",
        totalDefects: defects.length,
        defects,
        criticalDefectsCount: 0,
        majorDefectsCount: 0,
        minorDefectsCount: 0,
        decisionReason: `PANEL_INSPECTION_UNAVAILABLE: ${this.unavailableReason}`,
        frameCount: this.frames.length,
        durationMs
      };
    }

    let criticalCount = 0;
    let majorCount = 0;
    let minorCount = 0;

    for (const d of defects) {
      if (d.severity === "CRITICAL") criticalCount++;
      else if (d.severity === "MAJOR") majorCount++;
      else if (d.severity === "MINOR") minorCount++;
    }

    let rejected = false;
    let overallSeverity: SeverityLevel = "NONE";
    let decisionReason = "PANEL_PASS_CLEAN";

    if (criticalCount > 0) {
      rejected = true;
      overallSeverity = "CRITICAL";
      decisionReason = `REJECT_CRITICAL_DEFECT_DETECTED: Found ${criticalCount} critical defect(s)`;
    } else if (majorCount >= this.majorDefectRejectCount) {
      rejected = true;
      overallSeverity = "MAJOR";
      decisionReason = `REJECT_MAJOR_DEFECTS_EXCEEDED: Found ${majorCount} major defect(s) (threshold: ${this.majorDefectRejectCount})`;
    } else if (majorCount > 0) {
      rejected = false;
      overallSeverity = "MAJOR";
      decisionReason = `PASS_WITH_TOLERABLE_MAJOR: Found ${majorCount} major defect(s) (< threshold ${this.majorDefectRejectCount})`;
    } else if (minorCount > 0) {
      rejected = false;
      overallSeverity = "MINOR";
      decisionReason = `PASS_WITH_MINOR_DEFECTS: Found ${minorCount} minor defect(s)`;
    }

    return {
      panelId: this.panelId,
      inspectionState: rejected ? "REJECT" : "PASS",
      rejected,
      overallSeverity,
      totalDefects: defects.length,
      defects,
      criticalDefectsCount: criticalCount,
      majorDefectsCount: majorCount,
      minorDefectsCount: minorCount,
      decisionReason,
      frameCount: this.frames.length,
      durationMs
    };
  }

  public reset(): void {
    this.frames = [];
    this.uniqueDefectsMap.clear();
    this.hasUnavailableFrame = false;
    this.unavailableReason = undefined;
    this.startTime = 0;
    this.endTime = 0;
  }
}
