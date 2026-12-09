"""Ningún test de problemas escribe en la carpeta `media/` real."""

from pathlib import Path
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def media_temporal(tmp_path: Path, settings: Any) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path
