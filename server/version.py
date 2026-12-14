"""Version and public GitHub Releases metadata for Centro Lirmi."""

from __future__ import annotations

import os

APP_NAME = "Centro Lirmi"
APP_SLUG = "centro-lirmi"
APP_VERSION = "1.0.10"
DEFAULT_GITHUB_REPO = "ChyszEr1/centro-lirmi"


def get_github_repo() -> str:
    return (os.environ.get("CENTRO_LIRMI_GITHUB_REPO") or DEFAULT_GITHUB_REPO).strip()
