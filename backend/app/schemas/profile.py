from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ProfileJobType


class ProfileWrite(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    skills: list[str] = Field(default_factory=list)
    education: str = ""
    experience: str = ""
    projects: list[str] = Field(default_factory=list)
    preferred_roles: list[str] = Field(default_factory=list)
    preferred_location: str = ""
    job_type_preference: ProfileJobType = "any"


class ProfileRead(ProfileWrite):
    model_config = ConfigDict(from_attributes=True)

    id: int
