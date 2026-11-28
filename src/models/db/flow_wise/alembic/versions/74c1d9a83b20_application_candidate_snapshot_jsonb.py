"""add nullable JSONB application candidate snapshots

Legacy scalar snapshot columns are retained unchanged for now.

Revision ID: 74c1d9a83b20
Revises: 2c5e0822a643
Create Date: 2026-11-28
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "74c1d9a83b20"
down_revision: Union[str, None] = "2c5e0822a643"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column(
            "candidate_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    bind = op.get_bind()
    has_snapshots = bind.execute(
        sa.text(
            "SELECT EXISTS ("
            "SELECT 1 FROM applications WHERE candidate_snapshot IS NOT NULL"
            ")"
        )
    ).scalar()
    if has_snapshots:
        raise RuntimeError(
            "Cannot drop candidate_snapshot while application snapshots exist."
        )
    op.drop_column("applications", "candidate_snapshot")
