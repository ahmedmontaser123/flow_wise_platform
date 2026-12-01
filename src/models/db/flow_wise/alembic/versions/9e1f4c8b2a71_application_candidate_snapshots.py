"""add application candidate submission snapshots

Revision ID: 9e1f4c8b2a71
Revises: c3f1a9e7b2d4
Create Date: 2026-11-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9e1f4c8b2a71"
down_revision: Union[str, None] = "c3f1a9e7b2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("full_name_snapshot", sa.String(length=150), nullable=True))
    op.add_column("applications", sa.Column("email_snapshot", sa.String(length=255), nullable=True))
    op.add_column("applications", sa.Column("phone_snapshot", sa.String(length=20), nullable=True))
    op.add_column("applications", sa.Column("education_snapshot", sa.String(length=255), nullable=True))
    op.add_column("applications", sa.Column("portfolio_snapshot", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("applications", "portfolio_snapshot")
    op.drop_column("applications", "education_snapshot")
    op.drop_column("applications", "phone_snapshot")
    op.drop_column("applications", "email_snapshot")
    op.drop_column("applications", "full_name_snapshot")
