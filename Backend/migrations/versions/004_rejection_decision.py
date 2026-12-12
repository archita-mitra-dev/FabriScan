"""Separate inspection rejection decisions from physical actuation."""
from alembic import op
import sqlalchemy as sa

revision = "004_rejection_decision"
down_revision = "003_reconcile_panel_serial_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("inspection_logs")}
    if "rejection_decision" not in columns:
        op.add_column(
            "inspection_logs",
            sa.Column("rejection_decision", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        )
        # Historically this field recorded the model decision, not a confirmed
        # physical pulse. Preserve that decision and clear the unverified claim.
        op.execute("UPDATE inspection_logs SET rejection_decision = rejection_actuated")
        op.execute("UPDATE inspection_logs SET rejection_actuated = false")
        op.alter_column("inspection_logs", "rejection_decision", server_default=None)
    indexes = {index["name"] for index in inspector.get_indexes("inspection_logs")}
    if "ix_inspection_logs_rejection_decision" not in indexes:
        op.create_index("ix_inspection_logs_rejection_decision", "inspection_logs", ["rejection_decision"])


def downgrade() -> None:
    op.drop_index("ix_inspection_logs_rejection_decision", table_name="inspection_logs")
    op.drop_column("inspection_logs", "rejection_decision")
