"""CC__capture_v3_15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of CC__capture_v3_14c.py; imports point at the v15 copies.
CC__capture_v3_14c.py (13 Dec 2026): entry for capture v3_14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md), a copy of
CC__capture_v3_14a.py with the body import renamed.
CC__capture_v3_14a.py (13 Dec 2026): entry for capture v3_14a (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md), a copy of
CC__capture_v3_14.py with the body import renamed.

Body module: CC__capture_body_v3_14a.py, imported by name (no `import *`, spec 3.2).
Usage: python3 -I CC__capture_v3_14c.py OUTDIR [--masters DIR] [--step3 CSV] …
Tests: python3 -I test_CC__capture_v3_14a.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I omits script dir
from CC__capture_body_v3_15 import main  # noqa: E402

if __name__ == '__main__':
    main()
