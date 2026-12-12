"""Persist per-line camera safety state and heartbeat lease."""
from alembic import op
import sqlalchemy as sa


revision = "005_line_safety_lease"
down_revision = "004_rejection_decision"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("plant_lines")}
    if "runtime_status" not in columns:
        op.add_column(
            "plant_lines",
            sa.Column("runtime_status", sa.String(length=32), nullable=False, server_default="LINE_INTERRUPT_WARNING"),
        )
    if "safety_reason" not in columns:
        op.add_column(
            "plant_lines",
            sa.Column("safety_reason", sa.String(length=64), nullable=False, server_default="STARTUP_UNCONFIRMED"),
        )
    if "safety_updated_at" not in columns:
        op.add_column("plant_lines", sa.Column("safety_updated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("plant_lines")}
    for name in ("safety_updated_at", "safety_reason", "runtime_status"):
        if name in columns:
            op.drop_column("plant_lines", name)
