from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from .base import Base


class CvFile(Base):
    __tablename__ = "cv_files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(
        Integer,
        ForeignKey("candidates.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    file_path = Column(String(500), nullable=False)
    
    file_hash = Column(String(64), nullable=True) 

    created_at = Column(DateTime(timezone=True) ,nullable=False ,default=lambda: datetime.now(timezone.utc))

    
    candidate = relationship("Candidate", back_populates="cvs")
    parsed = relationship(
        "CvParsed",
        back_populates="cv_file",
        uselist=False,
        cascade="all, delete-orphan",
    )
    applications = relationship("Application", back_populates="cv_file")