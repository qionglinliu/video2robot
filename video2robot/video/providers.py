"""Common interface for video generation providers."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class VideoProvider(Protocol):
    """Minimal provider contract used by CLI and Web tasks."""

    def generate(
        self,
        prompt: str,
        output_path: str | Path,
        *,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
    ) -> str | Path:
        """Generate a video and return the output path."""
