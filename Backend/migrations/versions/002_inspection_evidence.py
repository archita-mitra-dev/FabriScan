"""Add panel traceability and in-database captured frame/mask evidence.

Revision ID: 002_inspection_evidence
Revises: 001_initial_schema
"""

from alembic import op
import sqlalchemy as sa

revision = "002_inspection_evidence"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inspection_logs", sa.Column("panel_serial_id", sa.String(128), nullable=True))
    op.create_index("ix_inspection_logs_panel_serial_id", "inspection_logs", ["panel_serial_id"])
    op.create_table(
        "inspection_evidence",
        sa.Column("inspection_id", sa.Uuid(), primary_key=True),
        sa.Column("frame_jpeg", sa.LargeBinary(), nullable=False),
        sa.Column("mask_png", sa.LargeBinary(), nullable=False),
        sa.Column("frame_sha256", sa.String(64), nullable=False),
        sa.Column("mask_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

def downgrade() -> None:
    op.drop_table("inspection_evidence")
    op.drop_index("ix_inspection_logs_panel_serial_id", table_name="inspection_logs")
    op.drop_column("inspection_logs", "panel_serial_id")
