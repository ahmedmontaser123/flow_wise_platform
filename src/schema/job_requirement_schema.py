
from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

SkillEntry = tuple[str, bool]
# Matches the JobRequirement model after migration aa7da30d5100
# (type/content/required were replaced by the JSONB column schema_definition).
class JobRequirementCreateRequest(BaseModel):
    job_id: int = Field(..., gt=0)
    schema_definition: dict[str, Any] = Field(...)
    weight: float = Field(default=1.0, gt=0)


class JobRequirementUpdateRequest(BaseModel):
    schema_definition: dict[str, Any] | None = None
    weight: float | None = Field(None, gt=0)

    @model_validator(mode="after")
    def validate_non_nullable_fields(self):
        non_nullable_fields = (
            "schema_definition",
            "weight",
        )

        for field_name in non_nullable_fields:
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"{field_name} cannot be null.")

        return self


class JobRequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    schema_definition: dict[str, Any]
    weight: float
    last_edited: datetime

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




