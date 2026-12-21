"""Default write locations under reports/. Dumps stay gitignored (reports/**)."""

from __future__ import annotations

import pathlib

from common.config import ROOT

REPORTS = ROOT / "reports"
S1 = REPORTS / "s1"
S2 = REPORTS / "s2"
S4 = REPORTS / "s4"
INGREDIENT_REVIEW_DIR = REPORTS / "ingredient-review"
# Unstamped name. refresh_review() writes ingredient-review-<DDMMYYYY-HHMM>.csv
# beside it. propose, apply, notes, and s4 --propose all use this stem and dir.
DEFAULT_REVIEW = INGREDIENT_REVIEW_DIR / "ingredient-review.csv"
LANGUAGE = REPORTS / "language"
CAL = REPORTS / "cal"
R4 = REPORTS / "r4"
DAILY = REPORTS / "daily"
DISCOVERY = REPORTS / "discovery"
CRAWL = REPORTS / "crawl"


def under(folder: pathlib.Path, name: str) -> pathlib.Path:
    """Return folder/name. Create folder at write time via ensure_parent()."""
    return folder / name


def ensure_parent(path: pathlib.Path | str) -> pathlib.Path:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
