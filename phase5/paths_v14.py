"""v14 paths (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.1): the masters folder, the helper-files folder and the
database. One masters folder: there is no CAPTURE_MASTERS setting (PO 11 Dec: drop it completely)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASTERS = (str(__import__('pathlib').Path(__file__).resolve().parents[1]) + '/input/masters/')
HELPER_FILES = MASTERS + 'helper-files/'
DB = os.path.join(ROOT, 'state', 'phase5.db')
CAPTURE = os.path.join(ROOT, 'ingredient-cleanup', 'capture-v3')
