"""Ship 5g: read-only template counts for `pipeline templates status`. Run with /usr/bin/python3 (the interpreter of
cc_loop.py and remeasure_loop.py, which this imports); prints one JSON line. Writes nothing.

  need_learn    len(cc_loop.candidates(state.json)): the sites a template session would be offered to, before the
                #597 re-screen. cc_loop's final screen (cc_loop.screen, at claim) can still skip some.
  rescreen_due  len(cc_loop_v2.due_for_rescreen(...)): page-count skips that will be screened again; those that
                pass join the candidates (the re-screen itself reads pages, so it is not run here).
  due_apply     len(remeasure_loop.due(remeasure-state.json)): templated sites with new or changed pages.

`--root DIR` reads DIR/state/*.db, DIR/input, DIR/reports and DIR/loop/*.json instead of the repo (tests only).
The functions are the loops' own (imported, not copied); only their path globals are pointed at --root.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

HEADLESS = Path(__file__).resolve().parents[1] / "phase4" / "cc-headless"
sys.path.insert(0, str(HEADLESS))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--root")
    args = a.parse_args()
    import cc_loop as cl            # noqa: E402  (imports phase4/cc-templates domain_run, apply, overnight)
    import cc_loop_v2 as v2         # noqa: E402
    import remeasure_loop as rl     # noqa: E402
    if args.root:
        root = Path(args.root)
        cl.ROOT = rl.ROOT = root
        cl.STATE = root / "loop" / "state.json"
        rl.STATE = root / "loop" / "remeasure-state.json"
    st = cl.load_state()
    need = cl.candidates(copy.deepcopy(st))
    rescreen = v2.due_for_rescreen(st, v2.phase4_counts())
    due = rl.due(rl.load_state())   # changes only its in-memory copy (seeded entries); never saved here
    print(json.dumps({"need_learn": len(need), "rescreen_due": len(rescreen), "due_apply": len(due),
                      "first_learn": need[:5], "first_apply": [d for d, _, _ in due[:5]]}), flush=True)


if __name__ == "__main__":
    main()
