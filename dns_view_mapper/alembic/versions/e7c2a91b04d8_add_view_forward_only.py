"""Add dns_view.forward_only

Revision ID: e7c2a91b04d8
Revises: c3e8b1a04d21
Create Date: 2026-12-01 12:40:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "e7c2a91b04d8"
down_revision = "c3e8b1a04d21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the nullable forward-all flag on a DNS view."""
    op.add_column(
        "dns_view",
        sa.Column("forward_only", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    """Remove the forward-all flag."""
    op.drop_column("dns_view", "forward_only")
