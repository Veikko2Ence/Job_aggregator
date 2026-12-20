from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ShortText = Annotated[str, Field(max_length=120)]
Skill = Annotated[str, Field(min_length=1, max_length=120)]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: ShortText = ""
    desired_position: str = Field(default="", max_length=255)
    country: ShortText = ""
    region: ShortText = ""
    city: ShortText = ""
    preferred_work_format: Literal["", "Удалённо", "Офис", "Гибрид"] = ""
    keywords: str = Field(default="", max_length=500)
    skills: list[Skill] = Field(default_factory=list, max_length=30)
    description: str = Field(default="", max_length=2000)
    notification_enabled: bool = False

    @model_validator(mode="after")
    def check_location(self):
        if (self.city or self.region) and not self.country:
            raise ValueError("Укажите страну для города или региона.")
        return self
