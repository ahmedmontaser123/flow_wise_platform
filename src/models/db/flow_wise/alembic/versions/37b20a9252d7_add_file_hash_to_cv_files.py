"""add file_hash to cv_files

Revision ID: 37b20a9252d7
Revises: 74c1d9a83b20
Create Date: 2026-12-01 23:07:43.928616

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '37b20a9252d7'
down_revision: Union[str, None] = '74c1d9a83b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column(
        "cv_files",
        sa.Column("file_hash", sa.String(length=64), nullable=True)
    )


def downgrade():
    op.drop_column("cv_files", "file_hash")