"""Maruti FabriScan - Unit Tests for Quality Calculations and Severity Logic.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.3 (FR-MET-02, FR-MET-03), 4.5.
"""

import pytest
from app.services.quality_service import QualityService
from app.schemas.defect import DefectDetectionInput
from app.core.constants import DefectClass, SeverityLevel, PanelSeverityLevel


def test_ftr_calculation():
    """Verify FTR formula: ((N_total - N_rejected) / N_total) * 100."""
    # Matches SRS Section 5.1 example: 4812 inspected, 14 defective -> 99.71%
    ftr = QualityService.calculate_ftr(4812, 14)
    assert ftr == 99.71

    # Zero rejects -> 100.00%
    assert QualityService.calculate_ftr(1000, 0) == 100.00

    # 100% rejects -> 0.00%
    assert QualityService.calculate_ftr(500, 500) == 0.00

    # Division by zero safety: N_total = 0 returns 100.00%
    assert QualityService.calculate_ftr(0, 0) == 100.00
    assert QualityService.calculate_ftr(-10, 0) == 100.00


def test_ppm_calculation():
    """Verify PPM formula: (N_rejected / N_total) * 1,000,000."""
    # Matches SRS Section 5.1 example: 14 defective out of 4812 -> 2909.39 PPM
    ppm = QualityService.calculate_ppm(4812, 14)
    assert round(ppm, 2) == 2909.39

    # Zero rejects -> 0.00 PPM
    assert QualityService.calculate_ppm(10000, 0) == 0.00

    # 50 out of 1,000,000 -> exactly 50.00 PPM
    assert QualityService.calculate_ppm(1_000_000, 50) == 50.00

    # Division by zero safety: N_total = 0 returns 0.00
    assert QualityService.calculate_ppm(0, 0) == 0.00
    assert QualityService.calculate_ppm(-5, 2) == 0.00


def test_ncr_trigger_rule():
    """Verify FR-VND-02: aggregate defect rate > 50 PPM triggers NCR."""
    assert QualityService.is_ncr_triggered(50.01) is True
    assert QualityService.is_ncr_triggered(500.0) is True
    assert QualityService.is_ncr_triggered(50.0) is False
    assert QualityService.is_ncr_triggered(49.99) is False


def test_panel_rejection_critical_defect():
    """A single critical defect must trip rejection immediately."""
    defects = [
        DefectDetectionInput(
            defect_class=DefectClass.SCRATCHES.value,
            confidence=0.95,
            surface_area_mm2=15.0,
            severity=SeverityLevel.CRITICAL.value,
            bbox_normalized=[0.1, 0.2, 0.3, 0.4]
        )
    ]
    rejected, severity, action = QualityService.evaluate_panel_decision(defects)
    assert rejected is True
    assert severity == PanelSeverityLevel.CRITICAL.value
    assert action == "REJECT_PNEUMATIC_DISPATCH"


def test_panel_rejection_multiple_major_defects():
    """3 or more MAJOR defects on a single panel must trip rejection."""
    major_defects = [
        DefectDetectionInput(
            defect_class=DefectClass.PITTED_SURFACE.value,
            confidence=0.88,
            surface_area_mm2=5.0,
            severity=SeverityLevel.MAJOR.value,
            bbox_normalized=[0.1, 0.1, 0.2, 0.2]
        )
        for _ in range(3)
    ]
    rejected, severity, action = QualityService.evaluate_panel_decision(major_defects)
    assert rejected is True
    assert severity == PanelSeverityLevel.MAJOR.value
    assert action == "REJECT_PNEUMATIC_DISPATCH"


def test_panel_acceptance_minor_defects():
    """Minor anomalies within tolerance must not reject the panel."""
    minor_defects = [
        DefectDetectionInput(
            defect_class=DefectClass.SCRATCHES.value,
            confidence=0.75,
            surface_area_mm2=1.2,
            severity=SeverityLevel.MINOR.value,
            bbox_normalized=[0.1, 0.1, 0.05, 0.05]
        )
    ]
    rejected, severity, action = QualityService.evaluate_panel_decision(minor_defects)
    assert rejected is False
    assert severity == PanelSeverityLevel.MINOR.value
    assert action == "HOLD_REVERT_READY"


def test_panel_acceptance_clean_part():
    """Defect-free panel must pass with severity NONE."""
    rejected, severity, action = QualityService.evaluate_panel_decision([])
    assert rejected is False
    assert severity == PanelSeverityLevel.NONE.value
    assert action == "HOLD_REVERT_READY"
