from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

QUALITY_FLAG_NAMES = (
    "lead_vocal_clear",
    "multiple_singers",
    "instrumental_bleed",
    "separation_artifact",
    "heavy_reverb",
    "heavy_compression",
    "autotune_or_pitch_correction",
    "clipping_or_distortion",
    "background_noise",
    "insufficient_vocal_content",
    "abrupt_phrase_boundary",
    "uncertain_technique",
    "duplicate_or_near_duplicate",
    "wrong_file",
    "other_quality_issue",
)


class ReviewerPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    display_name: str = Field(min_length=1, max_length=100)
    experience_level: str | None = Field(default=None, max_length=100)


class ClipMetadataPayload(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    singer_id: str | None = None
    performance_id: str | None = None
    song_id: str | None = None
    source_id: str | None = None
    source_track_id: str | None = None
    source_name: str | None = None
    source_type: (
        Literal[
            "public_dataset",
            "freesound",
            "direct_submission",
            "self_recording",
            "existing_archive",
            "other",
        ]
        | None
    ) = None
    recording_type: (
        Literal[
            "natural_phrase",
            "sustained_note",
            "scale",
            "exercise",
            "controlled_contrast",
            "phone_recording",
            "isolated_stem",
            "accompanied_singing",
            "other",
        ]
        | None
    ) = None
    microphone_type: str | None = None
    device_type: str | None = None
    genre_or_style: str | None = None
    language: str | None = None
    accompaniment_type: (
        Literal["a_cappella", "light_accompaniment", "full_instrumental", "unknown"] | None
    ) = None
    source_url: str | None = None
    uploader_or_creator: str | None = None
    license: str | None = None
    attribution_text: str | None = None
    consent_status: Literal[
        "unknown", "not_required", "obtained", "denied", "public_dataset_license"
    ] = "unknown"
    average_pitch: float | None = None
    commercial_use_allowed: bool = False
    download_date: str | None = None
    rejection_reason: str | None = None

    @model_validator(mode="after")
    def enforce_identity_and_rights(self) -> "ClipMetadataPayload":
        if self.singer_id and any(character.isspace() for character in self.singer_id):
            raise ValueError("singer_id must be a pseudonymous identifier without spaces")
        if (
            self.consent_status
            not in (
                "obtained",
                "not_required",
                "public_dataset_license",
            )
            and self.commercial_use_allowed
        ):
            raise ValueError(
                "Commercial use requires obtained consent or a source where consent is not required"
            )
        return self


class ReviewPayload(BaseModel):
    reviewer_id: int = Field(gt=0)
    strain: int = Field(ge=0, le=4)
    nasality: int = Field(ge=0, le=4)
    breath_support: int = Field(ge=0, le=4)
    projection: int = Field(ge=0, le=4)
    vocal_focus: int = Field(ge=0, le=4)
    reviewer_confidence: Literal["low", "medium", "high"]
    usable_for_training: bool = True
    lead_vocal_clear: bool = False
    multiple_singers: bool = False
    instrumental_bleed: bool = False
    separation_artifact: bool = False
    heavy_reverb: bool = False
    heavy_compression: bool = False
    autotune_or_pitch_correction: bool = False
    clipping_or_distortion: bool = False
    background_noise: bool = False
    insufficient_vocal_content: bool = False
    abrupt_phrase_boundary: bool = False
    uncertain_technique: bool = False
    duplicate_or_near_duplicate: bool = False
    wrong_file: bool = False
    other_quality_issue: bool = False
    notes: str = ""
    annotation_schema_version: str = "1.0.0"
    pass_kind: Literal["first", "repeat"] = "first"

    @model_validator(mode="after")
    def unusable_requires_reason(self) -> "ReviewPayload":
        if not self.usable_for_training and not any(
            getattr(self, name) for name in QUALITY_FLAG_NAMES
        ):
            raise ValueError(
                "Select at least one structured quality reason when marking a clip unusable"
            )
        return self
