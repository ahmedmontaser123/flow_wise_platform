from typing import Any

from pydantic import BaseModel, ConfigDict, computed_field


class Criterion(BaseModel):
    """One evaluated requirement/preference field or skill group entry."""

    model_config = ConfigDict(extra="forbid")

    key: str
    name: str
    required: bool
    score: float | None
    detail: str = ""
    note: str = ""
    match_type: str = "direct"

    @computed_field
    @property
    def status(self) -> str:
        if self.score is None:
            return "not_provided"

        if self.score >= 1:
            return "met"

        if self.score > 0:
            return "near_miss"

        return "not_met"

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "field": self.name,
            "required": self.required,
            "status": self.status,
            "score": self.score,
            "detail": self.detail,
            "match_type": self.match_type,
        }
