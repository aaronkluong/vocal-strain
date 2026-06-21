import json

from pipeline.paths import LABEL_SCHEMA_PATH


def test_label_schema_contains_requested_labels():
    schema = json.loads(LABEL_SCHEMA_PATH.read_text())
    names = {label["name"] for label in schema["labels"]}
    assert {
        "strain",
        "nasality",
        "pitch_instability",
        "breath_support",
        "projection",
        "vocal_focus",
    }.issubset(names)
