"""Initial schema creation for Maruti FabriScan AOI.
Includes plant_lines, batch_records, inspection_logs, defects, debit_notes, audit_logs.

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-10-08 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. plant_lines
    op.create_table(
        "plant_lines",
        sa.Column("line_id", sa.String(length=32), primary_key=True),
        sa.Column("plant_code", sa.String(length=16), nullable=False),
        sa.Column("station_name", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )

    # 2. suppliers
    op.create_table(
        "suppliers",
        sa.Column("supplier_code", sa.String(length=32), primary_key=True),
        sa.Column("supplier_name", sa.String(length=128), nullable=False),
        sa.Column("contact_email", sa.String(length=128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )

    # 3. users
    op.create_table(
        "users",
        sa.Column("user_id", sa.UUID(), primary_key=True),
        sa.Column("username", sa.String(length=64), nullable=False, unique=True),
        sa.Column("email", sa.String(length=128), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("full_name", sa.String(length=128), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("supplier_code", sa.String(length=32), nullable=True),
        sa.Column("station_scope", sa.String(length=64), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )
    op.create_index("ix_users_username", "users", ["username"])
    op.create_index("ix_users_role", "users", ["role"])

    # 4. batch_records
    op.create_table(
        "batch_records",
        sa.Column("batch_id", sa.String(length=64), primary_key=True),
        sa.Column("line_id", sa.String(length=32), sa.ForeignKey("plant_lines.line_id"), nullable=False),
        sa.Column("supplier_code", sa.String(length=32), sa.ForeignKey("suppliers.supplier_code"), nullable=False),
        sa.Column("material_grade", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_inspected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_defects", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("total_inspected >= 0", name="ck_batch_total_inspected_positive"),
        sa.CheckConstraint("total_defects >= 0", name="ck_batch_total_defects_positive"),
        sa.CheckConstraint("total_rejected >= 0", name="ck_batch_total_rejected_positive"),
        sa.CheckConstraint("total_rejected <= total_inspected", name="ck_batch_rejected_lte_inspected")
    )
    op.create_index("ix_batch_records_line_id", "batch_records", ["line_id"])
    op.create_index("ix_batch_records_supplier_code", "batch_records", ["supplier_code"])

    # 5. inspection_logs
    op.create_table(
        "inspection_logs",
        sa.Column("inspection_id", sa.UUID(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batch_id", sa.String(length=64), sa.ForeignKey("batch_records.batch_id"), nullable=False),
        sa.Column("station_id", sa.String(length=64), nullable=False),
        sa.Column("conveyor_speed_mps", sa.Numeric(6, 3), nullable=False),
        sa.Column("rejection_actuated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("overall_severity", sa.String(length=16), nullable=False, server_default="NONE"),
        sa.Column("total_defects_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("image_blob_uri", sa.Text(), nullable=True),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("inspection_id", "timestamp", name="pk_inspection_logs"),
        sa.CheckConstraint("conveyor_speed_mps >= 0", name="ck_inspection_conveyor_speed_non_negative"),
        sa.CheckConstraint("total_defects_count >= 0", name="ck_inspection_total_defects_non_negative")
    )
    op.create_index("ix_inspection_logs_batch_timestamp", "inspection_logs", ["batch_id", "timestamp"])
    op.create_index("ix_inspection_logs_station_timestamp", "inspection_logs", ["station_id", "timestamp"])
    op.create_index("ix_inspection_logs_severity_timestamp", "inspection_logs", ["overall_severity", "timestamp"])
    op.create_index("ix_inspection_logs_rejection_actuated", "inspection_logs", ["rejection_actuated"])

    # Convert to TimescaleDB hypertable if running on TimescaleDB
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        try:
            op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;")
            op.execute("SELECT create_hypertable('inspection_logs', 'timestamp', if_not_exists => TRUE);")
        except Exception:
            pass

    # 6. inspection_defects
    op.create_table(
        "inspection_defects",
        sa.Column("defect_id", sa.UUID(), primary_key=True),
        sa.Column("inspection_id", sa.UUID(), nullable=False),
        sa.Column("inspection_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("defect_class", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Numeric(6, 4), nullable=False),
        sa.Column("surface_area_mm2", sa.Numeric(10, 2), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("bbox_x", sa.Numeric(6, 4), nullable=True),
        sa.Column("bbox_y", sa.Numeric(6, 4), nullable=True),
        sa.Column("bbox_w", sa.Numeric(6, 4), nullable=True),
        sa.Column("bbox_h", sa.Numeric(6, 4), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint(
            "defect_class IN ('crazing', 'inclusion', 'patches', 'pitted_surface', 'rolled_in_scale', 'scratches')",
            name="ck_defect_valid_class"
        ),
        sa.CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_defect_confidence_range"),
        sa.CheckConstraint("surface_area_mm2 >= 0.0", name="ck_defect_surface_area_non_negative"),
        sa.CheckConstraint("severity IN ('MINOR', 'MAJOR', 'CRITICAL')", name="ck_defect_valid_severity")
    )
    op.create_index("ix_inspection_defects_inspection_id", "inspection_defects", ["inspection_id"])
    op.create_index("ix_inspection_defects_class_severity", "inspection_defects", ["defect_class", "severity"])

    # 7. vendor_debit_notes
    op.create_table(
        "vendor_debit_notes",
        sa.Column("debit_note_id", sa.String(length=64), primary_key=True),
        sa.Column("batch_id", sa.String(length=64), sa.ForeignKey("batch_records.batch_id"), nullable=False),
        sa.Column("supplier_code", sa.String(length=32), sa.ForeignKey("suppliers.supplier_code"), nullable=False),
        sa.Column("defect_rate_ppm", sa.Numeric(12, 2), nullable=False),
        sa.Column("threshold_ppm", sa.Numeric(12, 2), nullable=False, server_default="50.00"),
        sa.Column("total_inspected", sa.Integer(), nullable=False),
        sa.Column("total_rejected", sa.Integer(), nullable=False),
        sa.Column("penalty_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="GENERATED"),
        sa.Column("pdf_path", sa.Text(), nullable=True),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )
    op.create_index("ix_vendor_debit_notes_batch_id", "vendor_debit_notes", ["batch_id"])
    op.create_index("ix_vendor_debit_notes_supplier_code", "vendor_debit_notes", ["supplier_code"])

    # 8. calibration_configs
    op.create_table(
        "calibration_configs",
        sa.Column("calibration_id", sa.UUID(), primary_key=True),
        sa.Column("camera_id", sa.String(length=64), nullable=False),
        sa.Column("station_id", sa.String(length=64), nullable=False),
        sa.Column("pixels_per_mm", sa.Numeric(8, 4), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("created_by_user_id", sa.UUID(), sa.ForeignKey("users.user_id"), nullable=True),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("pixels_per_mm > 0.0", name="ck_calibration_pixels_per_mm_positive"),
        sa.CheckConstraint("version >= 1", name="ck_calibration_version_positive")
    )
    op.create_index("ix_calibration_configs_camera_id", "calibration_configs", ["camera_id"])
    op.create_index("ix_calibration_configs_station_id", "calibration_configs", ["station_id"])

    # 9. model_registry
    op.create_table(
        "model_registry",
        sa.Column("model_version", sa.String(length=64), primary_key=True),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("architecture", sa.String(length=64), nullable=False, server_default="YOLOv8-Seg"),
        sa.Column("quantization", sa.String(length=32), nullable=False, server_default="INT8"),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("confidence_threshold", sa.Numeric(4, 2), nullable=False, server_default="0.40"),
        sa.Column("iou_threshold", sa.Numeric(4, 2), nullable=False, server_default="0.45"),
        sa.Column("mask_threshold", sa.Numeric(4, 2), nullable=False, server_default="0.50"),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )

    # 10. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("audit_id", sa.UUID(), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.user_id"), nullable=True),
        sa.Column("station_id", sa.String(length=64), nullable=True),
        sa.Column("batch_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("payload_canonical_json", sa.Text(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("previous_hash", sa.String(length=64), nullable=True)
    )
    op.create_index("ix_audit_logs_event_timestamp", "audit_logs", ["event_type", "timestamp"])
    op.create_index("ix_audit_logs_batch_timestamp", "audit_logs", ["batch_id", "timestamp"])
    op.create_index("ix_audit_logs_sha256", "audit_logs", ["sha256_hash"])

    # 11. rejection_events
    op.create_table(
        "rejection_events",
        sa.Column("command_id", sa.String(length=64), primary_key=True),
        sa.Column("line_id", sa.String(length=32), nullable=False),
        sa.Column("station_id", sa.String(length=64), nullable=False),
        sa.Column("inspection_id", sa.UUID(), nullable=False),
        sa.Column("command", sa.String(length=64), nullable=False, server_default="TRIGGER_PNEUMATIC_EJECTOR"),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="250"),
        sa.Column("timestamp_us", sa.BigInteger(), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False, server_default="DISPATCHED"),
        sa.Column("gateway_type", sa.String(length=32), nullable=False, server_default="mock"),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()"))
    )
    op.create_index("ix_rejection_events_line_id", "rejection_events", ["line_id"])
    op.create_index("ix_rejection_events_inspection_id", "rejection_events", ["inspection_id"])


def downgrade() -> None:
    op.drop_table("rejection_events")
    op.drop_table("audit_logs")
    op.drop_table("model_registry")
    op.drop_table("calibration_configs")
    op.drop_table("vendor_debit_notes")
    op.drop_table("inspection_defects")
    op.drop_table("inspection_logs")
    op.drop_table("batch_records")
    op.drop_table("users")
    op.drop_table("suppliers")
    op.drop_table("plant_lines")
