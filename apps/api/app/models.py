from __future__ import annotations

from pydantic import BaseModel, Field


class ReviewPayload(BaseModel):
    reviewer_name: str = "expert_1"
    strain: int | None = Field(default=None, ge=0, le=4)
    nasality: int | None = Field(default=None, ge=0, le=4)
    pitch_instability: int | None = Field(default=None, ge=0, le=4)
    breath_support: int | None = Field(default=None, ge=0, le=4)
    projection: int | None = Field(default=None, ge=0, le=4)
    vocal_focus: int | None = Field(default=None, ge=0, le=4)
    separation_quality: int | None = Field(default=None, ge=0, le=4)
    usable_for_training: bool = True
    issue_flags: str = ""
    expert_comments: str = ""
