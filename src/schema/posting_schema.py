from datetime import datetime

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from models.enums import EmployType, ExperienceLevel, JobStatus
from .job_requirement_schema import JobRequirementSchema

SkillEntry = tuple[str, bool]



class PostingCreateRequest(BaseModel):
    """Creates a posting as DRAFT. Call /open to publish it.

    `title` is optional: if empty, the job title's name is used.
    """

    job_title_id: int
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str = Field(..., min_length=10)
    location: str | None = Field(default=None, max_length=255)
    employment_type: EmployType
    experience_level: ExperienceLevel | None = None
    weight: float = Field(default=1.0, gt=0)
    schema_definition: JobRequirementSchema = Field(default_factory=JobRequirementSchema)


class PostingUpdateRequest(BaseModel):
    job_title_id: int | None = None
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, min_length=10)
    location: str | None = Field(default=None, max_length=255)
    employment_type: EmployType | None = None
    experience_level: ExperienceLevel | None = None
    weight: float | None = Field(default=None, gt=0)
    schema_definition: JobRequirementSchema | None = None

    @model_validator(mode="after")
    def validate_explicit_nulls(self):
        fields_set = self.model_fields_set
        if "weight" in fields_set and self.weight is None:
            raise ValueError("weight cannot be null")
        if "schema_definition" in fields_set and self.schema_definition is None:
            raise ValueError("schema_definition cannot be null")
        return self


class PostingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_title_id: int | None
    title: str
    description: str
    location: str | None
    employment_type: EmployType
    experience_level: ExperienceLevel | None
    status: JobStatus
    created_by: int
    created_at: datetime
    updated_at: datetime
    applicants_count: int = 0
    weight: float = 1.0
    schema_definition: JobRequirementSchema = Field(default_factory=JobRequirementSchema)
