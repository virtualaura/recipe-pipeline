"""Single loader for config.yaml — every component reads constants through this."""

from __future__ import annotations

import functools
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


@functools.lru_cache(maxsize=1)
def load() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())
