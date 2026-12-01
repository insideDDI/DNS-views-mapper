"""Add dns_view.root_name_servers

Revision ID: b4e1d8c90a17
Revises: e7c2a91b04d8
Create Date: 2026-12-01 13:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "b4e1d8c90a17"
down_revision = "e7c2a91b04d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the nullable root name server setting on a DNS view."""
    op.add_column(
        "dns_view",
        sa.Column("root_name_servers", sa.String(), nullable=True),
    )


def downgrade() -> None:
    """Remove the root name server setting."""
    op.drop_column("dns_view", "root_name_servers")
