"""paths_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of paths_v14.py; imports point at the v15 copies.
v14 paths (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.1): the masters folder, the helper-files folder and the
database. One masters folder: there is no CAPTURE_MASTERS setting (PO 11 Dec: drop it completely)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASTERS = os.path.join(ROOT, 'input', 'masters', '')
HELPER_FILES = MASTERS + 'helper-files/'
DB = os.path.join(ROOT, 'state', 'phase5.db')
CAPTURE = os.path.join(ROOT, 'ingredient-cleanup', 'capture-v3')
