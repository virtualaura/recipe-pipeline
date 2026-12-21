"""Paths for Phase 5 scripts (P5-R62: Phase 5 code lives in phase5/). Adapted from phase4/working_set.py."""
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load() -> dict:
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def cfg() -> dict:
    """The `phase4` block of config.yaml (store paths: join_db, recipes_db, ...)."""
    return _load()["phase4"]


def _path(value: str) -> pathlib.Path:
    p = pathlib.Path(value)
    return p if p.is_absolute() else ROOT / p


def mirror_dir() -> pathlib.Path:
    return _path(_load()["paths"]["mirror_dir"])


def recipes_db() -> pathlib.Path:
    return _path(cfg()["recipes_db"])
