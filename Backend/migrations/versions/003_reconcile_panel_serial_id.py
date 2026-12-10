"""Ensure panel serial IDs exist in databases bootstrapped before migrations.

Revision ID: 003_reconcile_panel_serial_id
Revises: 002_inspection_evidence
"""

from alembic import op
import sqlalchemy as sa

revision = "003_reconcile_panel_serial_id"
down_revision = "002_inspection_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("inspection_logs")}
    if "panel_serial_id" not in columns:
        op.add_column("inspection_logs", sa.Column("panel_serial_id", sa.String(128), nullable=True))

    indexes = {index["name"] for index in inspector.get_indexes("inspection_logs")}
    if "ix_inspection_logs_panel_serial_id" not in indexes:
        op.create_index("ix_inspection_logs_panel_serial_id", "inspection_logs", ["panel_serial_id"])


def downgrade() -> None:
    op.drop_index("ix_inspection_logs_panel_serial_id", table_name="inspection_logs")
    op.drop_column("inspection_logs", "panel_serial_id")
