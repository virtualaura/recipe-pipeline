"""The only edits made to the copied code (21 Dec 2026): fixed paths to the old repositories become paths inside this one.
Each edit must match exactly once, else the run stops. Kept as the record of what differs from recipe-global-database."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = "/Users/laura/GitHub-mini2025/"
LJ, LV = "ROOT / 'state/legacy-join.db'", "ROOT / 'state/legacy-verify.db'"
CAP = "ingredient-cleanup/capture-v3/"
EDITS = [
    ("phase4/cc-templates/domain_run.py", f"Path('{OLD}supabase-recipe-processing/state/join.db')", LJ),
    ("phase4/cc-templates/domain_run.py", f"Path('{OLD}supabase-recipe-processing/state/verify.db')", LV),
    ("phase4/cc-templates/make_manifest.py", f"Path('{OLD}supabase-recipe-processing/state/join.db')", LJ),
    ("phase5/recipe_language.py", 'ROOT.parent / "supabase-recipe-processing" / "state" / "join.db"', LJ),
    ("phase5/loader.py", 'ROOT.parent / "supabase-recipe-processing/state/join.db"', LJ),
    ("phase5/loader_v2.py", 'ROOT.parent / "supabase-recipe-processing/state/join.db"', LJ),
    ("phase5/cat3_agreement.py", 'ROOT.parent / "supabase-recipe-processing" / "state" / "verify.db"', LV),
    ("pipeline/hygiene.py", f'"{OLD}supabase-recipe-processing/state/join.db"', 'ROOT / "state/legacy-join.db"'),
    ("phase5/helper_lists.py", f"'{OLD}supabase-recipe-labelling/masters/'", "str(__import__('pathlib').Path(__file__).resolve().parents[1]) + '/input/masters/'"),
    ("phase5/paths_v15.py", f"'{OLD}supabase-recipe-labelling/masters/'", "os.path.join(ROOT, 'input', 'masters', '')"),
    (CAP + "helpers_ship_v15.py", f"'{OLD}supabase-recipe-labelling/masters/helper-files/'", "str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/input/masters/helper-files/'"),
    (CAP + "build_to_classify_v15.py", f"'{OLD}supabase-recipe-labelling/masters/'", "str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/input/masters/'"),
    (CAP + "CC__capture_body_v3_15.py", f"'{OLD}supabase-recipe-labelling/masters/'", "str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/input/masters/'"),
    ("is-raw-cleanup-16DEC2026/is_raw_v2_measure.py", 'ROOT.parent / "supabase-recipe-labelling/masters/helper-files/RAW.csv"', 'ROOT / "input/masters/helper-files/RAW.csv"'),
    ("is-raw-cleanup-16DEC2026/is_raw_v4_words.py", f'"{OLD}supabase-recipe-labelling/masters/helper-files/"', 'str(__import__("pathlib").Path(__file__).resolve().parents[1]) + "/input/masters/helper-files/"'),
    ("pipeline/hygiene.py", 'join_path().with_name("verify.db")', 'join_path().with_name("legacy-verify.db")'),
    ("config.yaml", f"{OLD}recipe-global-database/mirror", "mirror"),
    ("config.yaml", f"{OLD}supabase-recipe-processing/state/join.db", "state/legacy-join.db"),
]

# Second pass, 21 Dec 2026: the same change in tests and in the older versions they compare with (docs/port/test-only-files.txt).
# Already applied; listed as a record.
TEST_EDITS = [('ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/'"),
    ('ingredient-cleanup/capture-v3/CC__capture_body_v3_14a.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/'"),
    ('ingredient-cleanup/capture-v3/CC__capture_body_v3_8.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/'"),
    ('ingredient-cleanup/capture-v3/helpers_ship.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/helper-files/'"),
    ('phase5/paths_v14.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/'"),
    ('phase5/test_ingredient_json_write_v15.py', "'/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/not-main/TIES.csv'")]

if __name__ == "__main__":
    for rel, a, b in EDITS:
        p = ROOT / rel
        s = p.read_text()
        assert s.count(a) == 1, (rel, a, s.count(a))
        p.write_text(s.replace(a, b))
    print(len(EDITS), "edits in", len({e[0] for e in EDITS}), "files")
