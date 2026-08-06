"""Compatibility entry point. Prefer: python -m scripts.create_clips --help."""

from scripts.create_clips import create_clips  # noqa: F401


if __name__ == "__main__":
    raise SystemExit("Use: uv run python -m scripts.create_clips --help")
