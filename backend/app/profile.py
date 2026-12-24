from typing import Literal

from pydantic import BaseModel, Field

Seniority = Literal["intern", "entry", "mid", "senior", "staff"]
RemotePref = Literal["required", "preferred", "no_preference"]


class Profile(BaseModel):
    """What we know about what a person wants next. Every field is optional until they tell us."""

    summary: str = Field("", description="One or two sentences, in their words, on what they want to do next.")
    background: str = Field("", max_length=3000, description="Candidate-reviewed professional background from a resume; never a raw resume.")
    stage: Literal['', 'student', 'graduate', 'working'] = ''
    availability: str = Field('', max_length=80)
    expected_pay: str = Field('', max_length=80, description='Optional compensation preference, not a verified salary filter.')
    target_roles: list[str] = Field(default_factory=list, description="Kinds of roles, e.g. 'backend engineer'.")
    skills: list[str] = Field(default_factory=list, description="Skills or tools they want to use.")
    seniority: Seniority | None = None
    job_type: Literal['any', 'internship'] = 'any'
    locations: list[str] = Field(default_factory=list, description="Cities or countries they would work in.")
    remote: RemotePref = "no_preference"
    wants: list[str] = Field(default_factory=list, description="What they want from the work itself.")
    dealbreakers: list[str] = Field(default_factory=list, description="Things they said they would never take.")
    avoid_companies: list[str] = Field(default_factory=list)

    def is_searchable(self) -> bool:
        return bool(self.target_roles or self.summary)

    def query_text(self) -> str:
        parts = [", ".join(self.target_roles), self.summary, ", ".join(self.wants), ", ".join(self.skills)]
        return ". ".join(p for p in parts if p)


def apply_update(profile: Profile, update: dict) -> Profile:
    """Fields present in `update` replace the stored value; fields left out are kept."""
    data = profile.model_dump()
    data.update({k: v for k, v in update.items() if k in Profile.model_fields and (v is not None or k == 'seniority')})
    return Profile.model_validate(data)
