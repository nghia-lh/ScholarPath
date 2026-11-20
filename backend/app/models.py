from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Profile(BaseModel):
    model_config = ConfigDict(extra='forbid')
    nationality: str | None = None
    degree_level: Literal['high_school', 'bachelor', 'master', 'phd'] | None = None
    degree_field: str | None = None
    gpa: float | None = Field(None, ge=0, le=4)
    ielts: float | None = Field(None, ge=0, le=9)
    toefl: float | None = Field(None, ge=0, le=120)
    research_years: float | None = Field(None, ge=0)
    budget_usd: float | None = Field(None, ge=0)
    target_level: str | None = 'master'
    preferred_countries: list[str] = Field(default_factory=list)

class Weights(BaseModel):
    financial: float = Field(0.5, ge=0)
    subject: float = Field(0.3, ge=0)
    academic_fit: float = Field(0.2, ge=0)

class AnalysisRequest(BaseModel):
    profile: Profile
    weights: Weights = Field(default_factory=Weights)
    changes: dict[str, str | float | int | None] | None = None
