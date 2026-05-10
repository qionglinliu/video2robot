"""Volcengine Ark / Seedance video generation client placeholder."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


class ArkSeedanceClient:
    """Configuration-ready placeholder for Ark / Seedance video generation.

    The real request shape depends on the exact Ark video generation endpoint
    and model access enabled in the user's Volcengine account.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_id: Optional[str] = None,
        endpoint: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ.get("ARK_API_KEY")
        self.model_id = model_id or os.environ.get("ARK_SEEDANCE_MODEL", "seedance")
        self.endpoint = endpoint or os.environ.get("ARK_SEEDANCE_ENDPOINT")
        if not self.api_key:
            raise ValueError("ARK_API_KEY required. Set it in .env before using Seedance.")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        prompt: str,
        output_path: str | Path,
        *,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
    ) -> Path:
        raise NotImplementedError(
            "Ark / Seedance provider is configured in the UI, but the exact API request "
            "has not been wired yet. Add the official endpoint/model parameters after "
            "Volcengine Ark access is enabled."
        )
