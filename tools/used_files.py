"""Which Python files the commands reach: imports plus file and module names written in the code (subprocess calls).
Writes docs/port/used-files.csv (file, used, reached from). Stops, and writes nothing, when an entry of the start list
does not exist: a renamed file would otherwise drop out of the list without a word. used_files.py"""
import ast, csv, re, subprocess, sys
from collections import deque
from pathlib import Path
R = Path(__file__).resolve().parents[1]
files = [f for f in subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.py", "*.sh"], cwd=R, capture_output=True, text=True).stdout.split("\n") if f and (R / f).exists()]
code = [f for f in files if not re.search(r"(^|/)(tests?/|test_|conftest)", f) and not f.startswith("tools/")]
code += [f for f in files if "count-ingredients-lines/count_ingredients_lines.py" in f]
S = set(code); byname = {}
for f in code: byname.setdefault(Path(f).name, []).append(f)
START = ["pipeline/__main__.py", "pipeline/records.py", "pipeline/raw_flag.py", "phase4/markup_census.py", "phase5/push_supabase.py", "phase5/push_loop.py", "phase5/run_sql.py", "phase5/archive_push_ledger.py",
         "phase4/cc-headless/category_report.py", "phase4/cc-headless/cc_loop_v2.py", "phase4/cc-headless/remeasure_loop.py", "phase4/cc-headless/fix_round.py", "phase4/cc-headless/po_pipeline_dashboard.py",
         "ingredient-cleanup/capture-v3/write_headings_csv_v15.py", "ingredient-cleanup/capture-v3/build_to_classify_v15.py", "crawl/a5_enumerate.py", "fetch/overnight_capture_v2.py", "fetch/queue_s2_batch.py", "fetch/seed_sitemap.py", "phase5/recipe_language.py"]
if missing := [f for f in START if f not in S]:
    sys.exit("start list entries that do not exist: " + ", ".join(missing))
def mod(m, here):
    out = []
    for base in ("", str(Path(here).parent) + "/", "phase4/cc-templates/", "phase4/cc-headless/", "phase5/", "ingredient-cleanup/capture-v3/", "is-raw-cleanup-16DEC2026/", "is-raw-cleanup-24NOV2026/"):
        p = base + m.replace(".", "/")
        for q in (p + ".py", p + "/__init__.py"):
            q = str(Path(q)); q in S and out.append(q)
        if out: break
    return out
seen, todo = {}, deque((f, "command") for f in START)
while todo:
    f, why = todo.popleft()
    if f in seen: continue
    seen[f] = why; text = (R / f).read_text(errors="replace")
    if not f.endswith(".py"):
        hits = {x for n in re.findall(r"[\w-]+\.(?:py|sh)", text) for x in byname.get(n, [])}
        todo.extend((h, f) for h in hits); continue
    tree = ast.parse(text)
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Import): names = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            b = n.module or ""
            if n.level: b = ".".join([*Path(f).parts[:-n.level], *([b] if b else [])])
            names = [b, *[f"{b}.{a.name}" for a in n.names]]
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and len(n.value) < 400:
            for x in re.findall(r"[\w/.-]+\.(?:py|sh)\b", n.value): todo.extend((h, f) for h in byname.get(Path(x).name, []))
            if re.fullmatch(r"[a-z]\w*(\.\w+)+", n.value): names = [n.value]
        for m in names: todo.extend((h, f) for h in mod(m, f))
(R / "docs/port").mkdir(parents=True, exist_ok=True)
with open(R / "docs/port/used-files.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["file", "used", "reached from"]); w.writerows([f, int(f in seen), seen.get(f, "")] for f in sorted(S))
print(len(S), "files,", len(seen), "used; not used:"); print("\n".join(sorted(S - set(seen))))
