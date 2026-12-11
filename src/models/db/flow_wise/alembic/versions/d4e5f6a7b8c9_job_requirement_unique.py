"""Enforce exactly one job requirement per job.

Adds a unique index on ``job_requirements.job_id`` and replaces the old
non-unique index. The migration aborts (instead of guessing) if duplicate
requirement rows already exist, because silently choosing a winner would lose
data.
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

# revision identifiers, used by Alembic.
revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "37b20a9252d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    duplicates = connection.execute(
        text(
            "SELECT job_id, count(*) AS n "
            "FROM job_requirements "
            "GROUP BY job_id "
            "HAVING count(*) > 1 "
            "ORDER BY job_id"
        )
    ).fetchall()

    if duplicates:
        details = ", ".join(f"job_id={row.job_id} (n={row.n})" for row in duplicates)
        raise RuntimeError(
            "Cannot add the unique job requirement index; duplicate rows exist: "
            f"{details}. Resolve them manually, then rerun the migration."
        )

    op.drop_index("ix_job_requirements_job_id", table_name="job_requirements")
    op.create_index(
        "uq_job_requirements_job_id",
        "job_requirements",
        ["job_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_job_requirements_job_id", table_name="job_requirements")
    op.create_index(
        "ix_job_requirements_job_id",
        "job_requirements",
        ["job_id"],
        unique=False,
    )
