# CC headless template sessions

One headless Claude Code session (`claude -p`) per domain writes an extraction template. A session starts from an empty context and a pre-built digest. Proposal: `headless-sessions-14OCT2026.md`. Model comparison: `model-comparison-14OCT2026.md`.

Uses the CC templates toolkit in `phase4/cc-templates/` (apply, checks, kit) read-only. Writes only under this directory.

## Files

- `digest.py DOMAIN`: writes `digest/DOMAIN.md` (screen counts, 20 sample URLs, fingerprint, inspect of 3 pages). No model call, no database write.
- `tool.py`: the only command a session may run. sample, fingerprint, inspect, probe, text, html, count, show, try. Read-only. `show` and `try` accept templates under `trials/` or `loop/` only.
- `prompts/domain.md`: the session prompt (task, tool, template format, PO rules).
- `run_trials.py --models M ... --domains D ...`: one session per model × domain, one at a time. Writes `trials/<model>/<domain>/{template.json, result.md, session.json, stderr.txt}`. Skips sessions that already have `session.json`.
  - Permissions: `dontAsk`, Bash limited to `tool.py`, Write/Edit limited to the trial directory, no MCP servers.
  - Reads denied: `phase4/cc-templates/`, `state/`, `reports/`, `tasks/`, `/private/tmp`, `~/.claude`, other models' trials.
- `score_trials.py`: trial templates against the latest saved reference template. Writes `trials/scores.csv`.
- `diffs.py`: example per-field differences. Writes to `trials/diffs.txt`.

## Autonomous loop (`cc_loop.py`, started 14-OCT)

- **Start:** `caffeinate -is nohup /usr/bin/python3 phase4/cc-headless/cc_loop.py --parallel 3 > phase4/cc-headless/loop/stdout.txt 2>&1 &`. Resumable: finished and skipped domains are not retried.
- **Stop:** `pkill -f cc_loop.py`. A run in progress (`domain_run.py`) finishes on its own.
- **Progress:**
  - `loop/loop.log` (one line per domain, with `/usage` before and after);
  - `loop/state.json`;
  - `reports/phase4/cc-templates/OVERNIGHT-STATUS.md` (one line per full run);
  - `git log`.
- **Pacing:**
  - `--parallel N` session slots, default 3 (14-OCT, after the plan change);
  - `/usage` is read before every session start;
  - a session starts only if window % + (sessions in flight + 1) × the measured cost of one session stays below 95%;
  - the cost per session is the median of the last 10 measurements (`window_per_session` in `loop/state.json`), 5% before any;
  - weekly use follows a straight line to 95% at the weekly reset (PO, 14-OCT);
  - every wait re-reads `/usage` after at most 15 minutes, so a plan change or an early reset is seen;
  - a session that ends on a usage limit is not recorded; the domain is retried.
- **Model:** Opus (`--model`).
- **The Mac must stay awake and online.** `caffeinate` prevents sleep while the loop runs. A reboot stops the loop; restart it with the start command.

## Fix rounds (`fix_round.py`, `regate.py`) — keep 3 sessions running

Usage that is not spent before the 5-hour window resets is lost (17-OCT: a round ran one session at a time and used 25% of a window). Before and during any fix round:

- **Run 3 headless sessions at once**, as the first loop did. `fix_round.py --domains D ... --parallel N` runs N at once; without `--parallel` it runs one. Two processes may run side by side (for example two domain lists); `loop/state.json` merges their records and commits retry on `.git/index.lock`.
- **Check:** `pgrep -f "claude -p" | wc -l` should be 3 while a round runs; `loop/inflight.json` counts sessions per process. Fewer means work is waiting: start the next domain list.
- **Queue the next list before the current one ends** (a chain script, as `chain_17oct.sh`), so no window passes idle.
- The `/usage` pacing still caps starts (window % + sessions × cost below 95%), so `--parallel` cannot overrun a window.
- Domain order: `reports/phase4/cc-templates/fixable-cat1-cat2-17OCT.csv` (pages a template change can fix in Cat1 or Cat2, per domain). Lists: `loop/fix-round-*.txt`.
- `state/phase4.db` is in WAL mode. When its last read-write connection closes, SQLite deletes `phase4.db-wal` and `-shm`, and every `mode=ro` open then fails with "unable to open database file" (17-OCT 21:28: 201 rerun domains and 13 domain runs failed). Keep one plain read connection open while rounds run (a Python process that connects, reads one row and sleeps). Check: `ls state/phase4.db-shm`. `rerun_all.sh` discards domain_run errors; check each domain's last run time in `cc-templates.db`, not the status lines.
- A rejected fix is kept on disk in `loop/work/<domain>.fix/`. `regate.py` re-tests it on its target pages plus the 150 sample pages; `--install` saves it after review.

## Not built yet

- a launchd agent to restart the loop after a reboot.

PO decisions are listed in `model-comparison-14OCT2026.md`.
