from datetime import datetime
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StrictInt,
    StrictStr,
    TypeAdapter,
    field_validator,
)
from models.enums import CandidateStatus
from typing import Optional


_email_adapter = TypeAdapter(EmailStr)


class EducationSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    degree: StrictStr
    University: StrictStr
    field_of_study: StrictStr
    graduation_year: StrictStr

    @field_validator("degree", "University", "field_of_study", "graduation_year")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be empty")
        return value


class LanguageSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    language: StrictStr
    proficiency: StrictStr

    @field_validator("language", "proficiency")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be empty")
        return value


class CandidateSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    full_name: StrictStr = Field(max_length=150)
    email: StrictStr = Field(max_length=255)
    phone: StrictStr | None = Field(default=None, max_length=20)
    location: StrictStr | None = None
    summary: StrictStr | None = None
    education: list[EducationSnapshot] = Field(default_factory=list)
    experience_level: StrictStr | None = None
    experience_years: StrictInt | None = None
    skills: list[StrictStr] = Field(default_factory=list)
    languages: list[LanguageSnapshot] = Field(default_factory=list)
    portfolio: list[StrictStr]

    @field_validator("full_name")
    @classmethod
    def reject_blank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Full name cannot be empty")
        return value

    @field_validator("email")
    @classmethod
    def validate_email_without_normalizing(cls, value: str) -> str:
        _email_adapter.validate_python(value)
        return value

    @field_validator("skills")
    @classmethod
    def validate_skill_names(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("Skill names cannot be empty")
        return values

    @field_validator("portfolio")
    @classmethod
    def validate_portfolio_values(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("Portfolio entries cannot be empty")
        return values


class CandidateCreateRequest(BaseModel):  # str | None 
    full_name: str = Field(...,min_length=4,max_length = 150)
    email: EmailStr
    phone: Optional[str] = Field(default=None, min_length=5 , max_length=20,pattern=r"^\+?[0-9]+$")
    education: Optional[str] = Field(default=None , min_length=6,max_length=255)
    portfolio: str | None = None


    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:

        if not value:
            raise ValueError("Full name cannot be empty")
        
        value = value.strip()
        if not all(char.isalpha() or char == " " for char in value):
            raise ValueError(
                "Full name must contain letters and spaces only"
            )

        return value

class CandidateUpdateStatus(BaseModel): # page fill data candidate ---> store database 
    model_config = ConfigDict(from_attributes=True)
    status: CandidateStatus | None = None


class CandidateResponse(CandidateCreateRequest):
    created_at: datetime
    status:CandidateStatus | None = None
    model_config = ConfigDict(from_attributes=True)
