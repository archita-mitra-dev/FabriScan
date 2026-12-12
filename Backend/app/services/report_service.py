"""Maruti FabriScan - Report Generation & Vendor Debit Note PDF Engine.
Specification: MSIL-FS-SRS-2026-V1.0 Sections 4.5 (FR-VND-02), 5.3.
Uses ReportLab to build deterministic ISO/IATF 16949 aligned PDF reports.
"""

import io
import re
from xml.sax.saxutils import escape
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, KeepTogether, PageBreak
from pathlib import Path
from typing import Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

from app.models.batch import BatchRecord
from app.models.supplier import Supplier
from app.models.inspection import InspectionLog
from app.models.evidence import InspectionEvidence
from app.models.defect import InspectionDefect
from app.models.rejection import VendorDebitNote
from app.services.quality_service import QualityService
from app.core.config import settings
from app.core.exceptions import EntityNotFoundException, ReportGenerationException
from app.utils.timestamps import format_display_ist, now_ist
from app.utils.hashing import compute_sha256


class ReportService:
    def __init__(self, session: AsyncSession):
        self.session = session

    def _sanitize_filename(self, batch_id: str) -> str:
        """Sanitizes batch identifier to prevent path traversal attacks."""
        sanitized = re.sub(r"[^a-zA-Z0-9_\-]", "_", batch_id)
        return f"MSIL_NCR_{sanitized}.pdf"

    async def generate_ncr_pdf(self, batch_id: str) -> Tuple[bytes, str]:
        """Generates the official Non-Conformance Report / Debit Note PDF for a batch."""
        # 1. Fetch batch
        batch_stmt = select(BatchRecord).where(BatchRecord.batch_id == batch_id)
        batch = (await self.session.execute(batch_stmt)).scalar_one_or_none()
        if not batch:
            raise EntityNotFoundException(f"Batch '{batch_id}' not found", "Batch", batch_id)

        # 2. Fetch supplier
        supp_stmt = select(Supplier).where(Supplier.supplier_code == batch.supplier_code)
        supplier = (await self.session.execute(supp_stmt)).scalar_one_or_none()
        supplier_name = supplier.supplier_name if supplier else batch.supplier_code

        # 3. Fetch or compute Debit Note
        dn_stmt = select(VendorDebitNote).where(VendorDebitNote.batch_id == batch_id)
        debit_note = (await self.session.execute(dn_stmt)).scalar_one_or_none()

        ppm = QualityService.calculate_ppm(batch.total_inspected, batch.total_rejected)
        ftr = QualityService.calculate_ftr(batch.total_inspected, batch.total_rejected)
        penalty_amount = debit_note.penalty_amount if debit_note else (
            settings.BASE_DEBIT_PENALTY_INR + (batch.total_rejected * settings.PER_DEFECT_PENALTY_INR)
        )
        debit_note_id = debit_note.debit_note_id if debit_note else f"MSIL-NCR-{batch.batch_id}"

        # 4. Fetch defect breakdown
        defect_breakdown_stmt = (
            select(
                InspectionDefect.defect_class,
                InspectionDefect.severity,
                func.count(InspectionDefect.defect_id).label("count"),
                func.sum(InspectionDefect.surface_area_mm2).label("total_area")
            )
            .join(InspectionLog, InspectionDefect.inspection_id == InspectionLog.inspection_id)
            .where(InspectionLog.batch_id == batch_id)
            .group_by(InspectionDefect.defect_class, InspectionDefect.severity)
        )
        defect_rows = (await self.session.execute(defect_breakdown_stmt)).all()
        evidence_rows = (await self.session.execute(
            select(InspectionLog, InspectionEvidence)
            .join(InspectionEvidence, InspectionEvidence.inspection_id == InspectionLog.inspection_id)
            .where(InspectionLog.batch_id == batch_id, InspectionLog.rejection_decision.is_(True))
            .order_by(InspectionLog.timestamp.desc())
            .limit(10)
        )).all()

        # 5. Build ReportLab PDF
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "TitleStyle",
            parent=styles["Heading1"],
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#1E3A8A"),  # Maruti Blue
            alignment=1
        )
        subtitle_style = ParagraphStyle(
            "SubTitleStyle",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#4B5563"),
            alignment=1
        )
        section_style = ParagraphStyle(
            "SectionStyle",
            parent=styles["Heading2"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#1F2937"),
            spaceBefore=10,
            spaceAfter=4
        )
        body_style = ParagraphStyle(
            "BodyStyle",
            parent=styles["Normal"],
            fontSize=8,
            leading=11
        )

        story = []

        # Header Block
        story.append(Paragraph("MARUTI SUZUKI INDIA LIMITED", title_style))
        story.append(Paragraph("PRESSING & BIW QUALITY ASSURANCE DIVISION — AIR-GAPPED AOI AUDIT", subtitle_style))
        story.append(Paragraph("NON-CONFORMANCE REPORT (NCR) & VENDOR DEBIT NOTE", ParagraphStyle(
            "NcrTitle",
            parent=title_style,
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#DC2626")  # Alert Red
        )))
        story.append(Spacer(1, 10))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#DC2626"), spaceAfter=12))

        # Metadata Table
        meta_data = [
            [
                Paragraph("<b>Debit Note ID:</b>", body_style),
                Paragraph(debit_note_id, body_style),
                Paragraph("<b>Audit Date (IST):</b>", body_style),
                Paragraph(format_display_ist(now_ist()), body_style),
            ],
            [
                Paragraph("<b>Production Batch:</b>", body_style),
                Paragraph(batch.batch_id, body_style),
                Paragraph("<b>Production Line:</b>", body_style),
                Paragraph(batch.line_id, body_style),
            ],
            [
                Paragraph("<b>Vendor Code:</b>", body_style),
                Paragraph(batch.supplier_code, body_style),
                Paragraph("<b>Vendor Name:</b>", body_style),
                Paragraph(supplier_name, body_style),
            ],
            [
                Paragraph("<b>Material Grade:</b>", body_style),
                Paragraph(batch.material_grade, body_style),
                Paragraph("<b>Batch Status:</b>", body_style),
                Paragraph(batch.status, body_style),
            ],
        ]
        meta_table = Table(meta_data, colWidths=[110, 150, 110, 150])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F9FAFB")),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7EB")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 12))

        # Quality & Statistical Process Control Summary
        story.append(Paragraph("STATISTICAL PROCESS CONTROL (SPC) METRICS", section_style))
        metrics_data = [
            ["Metric", "Measured Value", "Threshold Limit", "Compliance Status"],
            ["Total Inspected Panels", f"{batch.total_inspected:,} units", "-", "RECORDED"],
            ["Total Defective / Rejected", f"{batch.total_rejected:,} units", "0 Critical", "FAILED" if batch.total_rejected > 0 else "PASS"],
            ["First Time Right (FTR %)", f"{ftr:.2f} %", "≥ 99.50 %", "FAIL" if ftr < 99.50 else "PASS"],
            ["Defect Rate (PPM)", f"{ppm:,.2f} PPM", f"≤ {settings.PPM_NCR_THRESHOLD:.1f} PPM", "NON-CONFORMANT" if ppm > settings.PPM_NCR_THRESHOLD else "CONFORMANT"],
            ["Calculated Debit Recovery", f"INR {penalty_amount:,.2f}", "Clause 8.5.2 Recovery", "DEBIT INITIATED"]
        ]
        metrics_table = Table(metrics_data, colWidths=[150, 120, 120, 130])
        metrics_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9CA3AF")),
            ("TEXTCOLOR", (3, 3), (3, 4), colors.HexColor("#DC2626")),
        ]))
        story.append(metrics_table)
        story.append(Spacer(1, 12))

        # Defect Breakdown
        story.append(Paragraph("DEFECT SEGMENTATION BREAKDOWN (NEU / IATF 16949)", section_style))
        defect_data = [["Defect Class", "Severity Level", "Occurrences", "Total Surface Area (mm²)"]]
        if defect_rows:
            for r in defect_rows:
                defect_data.append([
                    r.defect_class,
                    r.severity,
                    str(r.count),
                    f"{float(r.total_area):.2f}"
                ])
        else:
            defect_data.append(["No defects recorded in batch", "-", "0", "0.00"])

        defect_table = Table(defect_data, colWidths=[140, 120, 120, 140])
        defect_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#374151")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
        ]))
        story.append(defect_table)
        story.append(Spacer(1, 16))
        if evidence_rows:
            story.append(Paragraph("REJECTED PANEL PHOTOGRAPHIC EVIDENCE (LATEST 10)", section_style))
            for inspection, evidence in evidence_rows:
                frame = ImageReader(io.BytesIO(evidence.frame_jpeg))
                mask = ImageReader(io.BytesIO(evidence.mask_png))
                frame_w, frame_h = frame.getSize()
                mask_w, mask_h = mask.getSize()
                frame_scale = min(235 / frame_w, 150 / frame_h)
                mask_scale = min(235 / mask_w, 150 / mask_h)
                story.append(KeepTogether([
                    Paragraph(f"<b>Panel:</b> {escape(inspection.panel_serial_id or str(inspection.inspection_id))} &nbsp; <b>Captured (IST):</b> {escape(format_display_ist(inspection.timestamp))}<br/><b>Inspection ID:</b> {inspection.inspection_id}<br/><b>Inspection audit SHA-256:</b> {inspection.sha256_hash}", body_style),
                    Table([[Image(io.BytesIO(evidence.frame_jpeg), width=frame_w * frame_scale, height=frame_h * frame_scale),
                            Image(io.BytesIO(evidence.mask_png), width=mask_w * mask_scale, height=mask_h * mask_scale)]], colWidths=[260, 260]),
                    Paragraph(f"Frame SHA-256: {evidence.frame_sha256}<br/>Mask SHA-256: {evidence.mask_sha256}", body_style),
                    Spacer(1, 12),
                ]))

        # Audit Integrity & Signatures
        audit_payload = {
            "debit_note_id": debit_note_id,
            "batch_id": batch.batch_id,
            "ppm": ppm,
            "ftr": ftr,
            "penalty_amount": penalty_amount,
            "generated_at": now_ist().isoformat()
        }
        report_sha256 = compute_sha256(audit_payload)

        story.append(Paragraph("IATF 16949 SECTION 8.5.2 TAMPER-PROOF AUDIT DIGEST", section_style))
        story.append(Paragraph(
            f"<b>Cryptographic SHA-256 Digest:</b> <font face='Courier'>{report_sha256}</font>",
            body_style
        ))
        story.append(Spacer(1, 20))

        # Signature Blocks
        sig_data = [
            [
                Paragraph("___________________________________<br/><b>Plant QA Supervisor</b><br/>MSIL Press Shop Operations", body_style),
                Paragraph("___________________________________<br/><b>Supplier Representative</b><br/>Tier-1 Quality Assurance", body_style)
            ]
        ]
        sig_table = Table(sig_data, colWidths=[260, 260])
        sig_table.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(sig_table)

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        filename = self._sanitize_filename(batch_id)

        # Save to disk
        file_path = settings.reports_dir / filename
        file_path.write_bytes(pdf_bytes)

        return pdf_bytes, filename
