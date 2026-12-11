from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .base import Base


class JobRequirement(Base):
    """The requirement schema and matching weight for exactly one job."""

    __tablename__ = "job_requirements"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(
        Integer,
        ForeignKey("jobs.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    last_edited = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )
    schema_definition = Column(JSONB, nullable=False)
    weight = Column(Float, default=1.0, nullable=False)

    # Relationship
    job = relationship(
        "Job",
        back_populates="requirement",
    )


# A job has exactly one requirement row. This is the database-level guarantee
# that removes the old "multiple JobRequirement records" runtime checks.
Index("uq_job_requirements_job_id", JobRequirement.job_id, unique=True)
