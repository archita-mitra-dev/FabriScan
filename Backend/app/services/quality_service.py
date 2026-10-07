"""Maruti FabriScan - Statistical Quality & Metric Calculation Service.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.3 (FR-MET-02, FR-MET-03), 4.5 (FR-VND-02).
"""

from typing import List, Tuple
from decimal import Decimal, ROUND_HALF_UP

from app.core.constants import (
    DefectClass,
    SeverityLevel,
    PanelSeverityLevel,
    PPM_NCR_THRESHOLD,
    DEFAULT_MAJOR_DEFECT_REJECT_COUNT
)
from app.schemas.defect import DefectDetectionInput


class QualityService:
    """Provides authoritative, deterministic quality metric calculations."""

    @staticmethod
    def calculate_ftr(total_inspected: int, total_rejected: int) -> float:
        """Calculates First Time Right (FTR) percentage:
        FTR = ((N_total - N_rejected) / N_total) * 100
        
        Specification: Handled safely when N_total == 0 (returns 100.00%).
        """
        if total_inspected <= 0:
            return 100.00

        # Use Decimal for monetary/IATF precision
        n_total = Decimal(str(total_inspected))
        n_rejected = Decimal(str(total_rejected))
        ftr_dec = ((n_total - n_rejected) / n_total) * Decimal("100")
        return float(ftr_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    @staticmethod
    def calculate_ppm(total_inspected: int, total_rejected: int) -> float:
        """Calculates Parts Per Million (PPM) defect rate:
        PPM = (N_rejected / N_total) * 1,000,000
        
        Specification: Handled safely when N_total == 0 (returns 0.00).
        """
        if total_inspected <= 0:
            return 0.00

        n_total = Decimal(str(total_inspected))
        n_rejected = Decimal(str(total_rejected))
        ppm_dec = (n_rejected / n_total) * Decimal("1000000")
        return float(ppm_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    @staticmethod
    def is_ncr_triggered(ppm: float) -> bool:
        """FR-VND-02: Defect density exceeding 50 PPM triggers automated NCR."""
        return ppm > PPM_NCR_THRESHOLD

    @staticmethod
    def evaluate_panel_decision(
        defects: List[DefectDetectionInput],
        major_reject_threshold: int = DEFAULT_MAJOR_DEFECT_REJECT_COUNT
    ) -> Tuple[bool, str, str]:
        """Evaluates whether a physical stamped/welded panel must be rejected:
        - Any CRITICAL anomaly -> REJECT
        - Major anomalies >= major_reject_threshold (default 3) -> REJECT
        - Otherwise -> PASS

        Returns:
            Tuple of (rejected: bool, overall_severity: str, line_action: str)
        """
        if not defects:
            return False, PanelSeverityLevel.NONE.value, "HOLD_REVERT_READY"

        critical_count = sum(1 for d in defects if d.severity == SeverityLevel.CRITICAL.value)
        major_count = sum(1 for d in defects if d.severity == SeverityLevel.MAJOR.value)

        if critical_count > 0:
            return True, PanelSeverityLevel.CRITICAL.value, "REJECT_PNEUMATIC_DISPATCH"

        if major_count >= major_reject_threshold:
            return True, PanelSeverityLevel.MAJOR.value, "REJECT_PNEUMATIC_DISPATCH"

        overall_sev = PanelSeverityLevel.MAJOR.value if major_count > 0 else PanelSeverityLevel.MINOR.value
        return False, overall_sev, "HOLD_REVERT_READY"
