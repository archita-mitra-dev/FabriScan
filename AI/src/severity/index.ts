import { DefectClassName, SeverityLevel, DefectDetection } from "../types/index.js";
export * from "./panel.js";

/**
 * Deterministic Severity Rules based directly on Specification Section 42:
 *
 * Scratches:
 *  < 2.0 mm² => MINOR
 *  2.0 - 10.0 mm² => MAJOR
 *  > 10.0 mm² => CRITICAL
 *
 * Crazing:
 *  N/A => MINOR (no minor crazing)
 *  < 1.0 mm² => MAJOR
 *  >= 1.0 mm² => CRITICAL (zero-tolerance)
 *
 * Rolled-In Scale:
 *  < 5.0 mm² => MINOR
 *  5.0 - 15.0 mm² => MAJOR
 *  > 15.0 mm² => CRITICAL
 *
 * Pitted Surface:
 *  < 3.0 mm² => MINOR
 *  3.0 - 8.0 mm² => MAJOR
 *  > 8.0 mm² => CRITICAL
 *
 * Inclusion:
 *  < 1.5 mm² => MINOR
 *  1.5 - 5.0 mm² => MAJOR
 *  > 5.0 mm² => CRITICAL
 *
 * Patches:
 *  N/A => MINOR
 *  < 4.0 mm² => MAJOR
 *  >= 4.0 mm² => CRITICAL
 */

export class SeverityModule {
  /**
   * Classify severity of an individual defect based on its class and physical area (mm²)
   */
  public classifySeverity(
    className: DefectClassName,
    areaMm2: number
  ): Exclude<SeverityLevel, "NONE"> {
    switch (className) {
      case "scratches":
        if (areaMm2 < 2.0) return "MINOR";
        if (areaMm2 <= 10.0) return "MAJOR";
        return "CRITICAL";

      case "crazing":
        // Crazing has zero tolerance - no minor category
        if (areaMm2 < 1.0) return "MAJOR";
        return "CRITICAL";

      case "rolled_in_scale":
        if (areaMm2 < 5.0) return "MINOR";
        if (areaMm2 <= 15.0) return "MAJOR";
        return "CRITICAL";

      case "pitted_surface":
        if (areaMm2 < 3.0) return "MINOR";
        if (areaMm2 <= 8.0) return "MAJOR";
        return "CRITICAL";

      case "inclusion":
        if (areaMm2 < 1.5) return "MINOR";
        if (areaMm2 <= 5.0) return "MAJOR";
        return "CRITICAL";

      case "patches":
        if (areaMm2 < 4.0) return "MAJOR";
        return "CRITICAL";

      default:
        return "MAJOR";
    }
  }

  /**
   * Evaluates if a single defect is critical
   */
  public isCritical(severity: SeverityLevel): boolean {
    return severity === "CRITICAL";
  }

  /**
   * Determine overall panel inspection decision:
   * 1. If any defect is CRITICAL -> REJECT
   * 2. If number of MAJOR defects >= majorDefectRejectCount (default 3) -> REJECT
   * 3. Otherwise -> PASS
   */
  public evaluateInspectionDecision(
    defects: DefectDetection[],
    majorThreshold = 3
  ): { rejected: boolean; overallSeverity: SeverityLevel; reason: string } {
    if (defects.length === 0) {
      return { rejected: false, overallSeverity: "NONE", reason: "NO_DEFECT" };
    }

    let hasCritical = false;
    let majorCount = 0;
    let minorCount = 0;

    for (const d of defects) {
      if (d.severity === "CRITICAL") {
        hasCritical = true;
      } else if (d.severity === "MAJOR") {
        majorCount++;
      } else if (d.severity === "MINOR") {
        minorCount++;
      }
    }

    if (hasCritical) {
      return {
        rejected: true,
        overallSeverity: "CRITICAL",
        reason: "CRITICAL_DEFECT_DETECTED"
      };
    }

    if (majorCount >= majorThreshold) {
      return {
        rejected: true,
        overallSeverity: "MAJOR",
        reason: `MAJOR_DEFECTS_EXCEEDED_THRESHOLD (${majorCount} >= ${majorThreshold})`
      };
    }

    if (majorCount > 0) {
      return {
        rejected: false,
        overallSeverity: "MAJOR",
        reason: "TOLERABLE_MAJOR_DEFECTS"
      };
    }

    return {
      rejected: false,
      overallSeverity: "MINOR",
      reason: "MINOR_DEFECTS_WITHIN_TOLERANCE"
    };
  }

  /**
   * Calculate First Time Right (FTR): ((Ntotal - Nrejected) / Ntotal) * 100
   */
  public calculateFTR(nTotal: number, nRejected: number): number {
    if (nTotal <= 0) return 100.0;
    const ftr = ((nTotal - nRejected) / nTotal) * 100.0;
    return Math.round(ftr * 100) / 100;
  }

  /**
   * Calculate Parts Per Million (PPM): (Nrejected / Ntotal) * 1,000,000
   */
  public calculatePPM(nTotal: number, nRejected: number): number {
    if (nTotal <= 0) return 0;
    const ppm = (nRejected / nTotal) * 1000000;
    return Math.round(ppm);
  }
}
