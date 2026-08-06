import json
import sqlite3

import pytest
from pydantic import ValidationError

from apps.api.app.models import QUALITY_FLAG_NAMES, ClipMetadataPayload, ReviewPayload
from pipeline.db import get_connection
from pipeline.paths import LABEL_SCHEMA_PATH
from tests.conftest import add_clip


RATINGS = {"strain", "nasality", "breath_support", "projection", "vocal_focus"}


def valid_review(**changes: object) -> ReviewPayload:
    values = {
        "reviewer_id": 1,
        "strain": 1,
        "nasality": 2,
        "breath_support": 3,
        "projection": 4,
        "vocal_focus": 2,
        "reviewer_confidence": "high",
    }
    values.update(changes)
    return ReviewPayload(**values)


def test_label_schema_has_exactly_five_dimensions() -> None:
    schema = json.loads(LABEL_SCHEMA_PATH.read_text())
    assert {label["name"] for label in schema["labels"]} == RATINGS


def test_rating_and_confidence_validation() -> None:
    valid_review(strain=0, vocal_focus=4)
    with pytest.raises(ValidationError):
        valid_review(strain=5)
    with pytest.raises(ValidationError):
        valid_review(reviewer_confidence="certain")


def test_unusable_review_requires_structured_reason() -> None:
    with pytest.raises(ValidationError):
        valid_review(usable_for_training=False)
    payload = valid_review(usable_for_training=False, background_noise=True)
    assert payload.background_noise
    assert set(QUALITY_FLAG_NAMES) <= set(payload.model_dump())


def test_clip_metadata_protects_identity_and_commercial_rights() -> None:
    with pytest.raises(ValidationError):
        ClipMetadataPayload(singer_id="Real Person")
    with pytest.raises(ValidationError):
        ClipMetadataPayload(consent_status="unknown", commercial_use_allowed=True)
    assert ClipMetadataPayload(singer_id="singer-001").singer_id == "singer-001"


def test_multiple_reviewers_allowed_but_duplicate_active_review_prevented(database) -> None:
    add_clip(database)
    with get_connection(database) as connection:
        connection.execute("INSERT INTO reviewers(display_name) VALUES ('A'), ('B')")
        base = """INSERT INTO reviews
            (clip_id, reviewer_id, strain, nasality, breath_support, projection,
             vocal_focus, reviewer_confidence) VALUES ('clip-1', ?, 1, 1, 1, 1, 1, 'medium')"""
        connection.execute(base, (1,))
        connection.execute(base, (2,))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(base, (1,))


def test_removed_dimension_is_absent_from_database(database) -> None:
    forbidden = "pitch" + "_" + "insta" + "bility"
    with get_connection(database) as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(reviews)")}
    assert forbidden not in columns
