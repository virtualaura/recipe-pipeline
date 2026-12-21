#!/bin/bash
# Rerun templated domains with the current checks (Python only), in parallel (PO standing order, 18-OCT).
# Usage: bash phase4/cc-headless/rerun_all.sh [DOMAIN_LIST_FILE] [NOTE]
# Env: RERUN_PAR   domains at once from this list (default 3)
#      MAX_RUNS    domain_run.py processes on the machine, other processes' included (default 4)
#      WORKERS     workers per domain run (default 4)
#      SINCE       'YYYY-MM-DD HH:MM:SS': skip domains whose last run finished after it (resume a stopped rerun)
LIST="${1:+$(cd "$(dirname "$1")" && pwd)/$(basename "$1")}"
NOTE="${2:-rerun with the current checks}"
PAR="${RERUN_PAR:-3}"; MAX="${MAX_RUNS:-4}"; WORKERS="${WORKERS:-4}"
cd "$(dirname "$0")/../cc-templates"
DB="file:../../state/cc-templates.db?mode=ro"
if [ -n "$LIST" ]; then DOMAINS=$(cat "$LIST"); else DOMAINS=$(sqlite3 "$DB" "select d.domain from domain d join (select distinct domain from template_version) t using(domain) order by d.pages desc"); fi
ERRLOG=../cc-headless/loop/rerun-errors.log
FAILS=$(mktemp)

one() {
  # A failed run is reported, never given a status line (17-OCT: the status line looked like a finished run)
  local d="$1" out
  if out=$(/usr/bin/python3 domain_run.py run "$d" --workers "$WORKERS" 2>&1); then
    /usr/bin/python3 overnight.py line "$d" --usage "$NOTE"
  else
    echo "$d" >> "$FAILS"
    echo "$(date '+%Y-%m-%d %H:%M:%S') $d: domain_run FAILED: $(echo "$out" | tail -1)" | tee -a "$ERRLOG"
  fi
}

for d in $DOMAINS; do
  if [ -n "$SINCE" ]; then
    done_at=$(sqlite3 "$DB" "select max(finished_at) >= cast(strftime('%s', '$SINCE', 'utc') as integer) from run where domain='$d'")
    [ "$done_at" = "1" ] && continue
  fi
  pgrep -f "domain_run.py run $d " >/dev/null && continue   # already running in another process (a kept fix)
  while [ "$(jobs -rp | wc -l)" -ge "$PAR" ] || [ "$(pgrep -f 'domain_run.py run' | wc -l)" -ge "$MAX" ]; do sleep 5; done
  one "$d" &
  sleep 1
done
wait
/usr/bin/python3 ../cc-headless/summary.py
echo "rerun-all done: $(wc -l < "$FAILS" | tr -d ' ') failed (see $ERRLOG)"
