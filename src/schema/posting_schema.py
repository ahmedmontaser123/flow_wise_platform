from datetime import datetime

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from models.enums import EmployType, ExperienceLevel, JobStatus


SkillEntry = tuple[str, bool]


class EducationRequirement(BaseModel):
    degree: tuple[str, bool]
    field_of_study: list[tuple[str, bool]] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            raise ValueError("Education entry must be an object")
        degree = value.get("degree")
        fields = value.get("field_of_study", [])
        if not isinstance(degree, list) or len(degree) != 2:
            raise ValueError("degree must contain exactly a name and a boolean")
        if not isinstance(degree[0], str) or not degree[0].strip():
            raise ValueError("degree name must be a non-empty string")
        if not isinstance(degree[1], bool):
            raise ValueError("degree required flag must be a boolean")
        if not isinstance(fields, list):
            raise ValueError("field_of_study must be a list")

        normalized_fields = []
        seen = set()
        for field in fields:
            if not isinstance(field, list) or len(field) != 2:
                raise ValueError("field_of_study entries must contain a name and a boolean")
            name, required = field
            if not isinstance(name, str) or not name.strip():
                raise ValueError("field-of-study name must be a non-empty string")
            if not isinstance(required, bool):
                raise ValueError("field-of-study required flag must be a boolean")
            key = name.strip().casefold()
            if key in seen:
                continue
            seen.add(key)
            normalized_fields.append([name.strip(), required])

        return {
            "degree": [degree[0].strip(), degree[1]],
            "field_of_study": normalized_fields,
        }


class JobRequirementSchema(BaseModel):
    responsibilities: str = ""
    requirements: str = ""
    location_required: bool = False
    experience_level_required: bool = False
    education: list[EducationRequirement] = Field(default_factory=list)
    skills: list[SkillEntry] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("schema_definition cannot be null")
        if not isinstance(value, dict):
            raise ValueError("schema_definition must be an object")

        responsibilities = value.get("responsibilities", "")
        requirements = value.get("requirements", "")
        location_required = value.get("location_required", False)
        experience_required = value.get("experience_level_required", False)
        education = value.get("education", [])
        skills = value.get("skills", [])

        if not isinstance(responsibilities, str):
            raise ValueError("responsibilities must be a string")
        if not isinstance(requirements, str):
            raise ValueError("requirements must be a string")
        if not isinstance(location_required, bool):
            raise ValueError("location_required must be a boolean")
        if not isinstance(experience_required, bool):
            raise ValueError("experience_level_required must be a boolean")
        if not isinstance(education, list):
            raise ValueError("education must be a list")
        if not isinstance(skills, list):
            raise ValueError("skills must be a list")

        normalized_skills = {}
        skill_order = []
        for entry in skills:
            if not isinstance(entry, list) or len(entry) != 2:
                raise ValueError("skill entries must contain a name and a boolean")
            name, required = entry
            if not isinstance(name, str) or not name.strip():
                raise ValueError("skill name must be a non-empty string")
            if not isinstance(required, bool):
                raise ValueError("skill required flag must be a boolean")
            display_name = name.strip()
            key = (display_name.casefold(), required)
            if key not in normalized_skills:
                skill_order.append(key)
                normalized_skills[key] = [display_name, required]

        return {
            "responsibilities": responsibilities.strip(),
            "requirements": requirements.strip(),
            "location_required": location_required,
            "experience_level_required": experience_required,
            "education": education,
            "skills": [normalized_skills[key] for key in skill_order],
        }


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
