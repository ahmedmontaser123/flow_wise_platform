"""add application ATS scoring fields

Revision ID: 2c5e0822a643
Revises: 9e1f4c8b2a71
Create Date: 2026-11-26 11:45:06.341802

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2c5e0822a643'
down_revision: Union[str, None] = '9e1f4c8b2a71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("ats_score", sa.Float(), nullable=True)
    )

    op.add_column(
        "applications",
        sa.Column("score_breakdown", sa.JSON(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("applications", "score_breakdown")
    op.drop_column("applications", "ats_score")
