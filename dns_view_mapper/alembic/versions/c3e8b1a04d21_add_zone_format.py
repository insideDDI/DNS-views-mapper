"""Add zone.zone_format

Revision ID: c3e8b1a04d21
Revises: 4a4fe43129ef
Create Date: 2026-12-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c3e8b1a04d21"
down_revision = "4a4fe43129ef"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the nullable zone format column."""
    op.add_column("zone", sa.Column("zone_format", sa.String(), nullable=True))


def downgrade() -> None:
    """Remove the zone format column."""
    op.drop_column("zone", "zone_format")
