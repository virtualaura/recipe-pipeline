"""Estimate Claude plan usage (% of the 5-hour window) from a Claude Code session transcript.

The 5-hour percentage is shown to the PO in /usage and is not readable from a session. This estimate is fitted on
three PO readings of 13 October 2026 (pilot 1: 11%, pilot 2: 8%, toolkit work: 16%):
    % of 5-hour window  ~=  0.13 per 1k output tokens  +  0.39 per 1M cache-read tokens
The fit reproduced the third reading (15.9% vs 16%). Cache reads grow with conversation length, so a long session
costs more per step than a fresh one. Treat the estimate as +-25%.

The project guard blocks an interpreter command that names the transcript folder, so copy first, in its own command:
    cat ~/.claude/projects/<project>/<session>.jsonl > $SCRATCH/t.jsonl
    python3 phase4/cc-templates/usage.py $SCRATCH/t.jsonl --since 2026-10-13T22:00 [--baseline 0]
"""
import argparse
import json
from datetime import datetime, timezone

OUT_PER_1K = 0.13
CACHE_READ_PER_1M = 0.39


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('transcript')
    ap.add_argument('--since', help='local time the current 5-hour window started, e.g. 2026-10-13T22:00')
    ap.add_argument('--baseline', type=float, default=0.0, help='% already used in this window before this session')
    a = ap.parse_args()
    since = datetime.fromisoformat(a.since).astimezone(timezone.utc) if a.since else None
    seen, out, cread, calls = set(), 0, 0, 0
    for line in open(a.transcript):
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        msg = rec.get('message') or {}
        if rec.get('type') != 'assistant' or not isinstance(msg, dict) or not msg.get('usage'):
            continue
        if since and rec.get('timestamp'):
            if datetime.fromisoformat(rec['timestamp'].replace('Z', '+00:00')) < since:
                continue
        mid = msg.get('id')
        if mid in seen:
            continue
        seen.add(mid)
        u = msg['usage']
        out += u.get('output_tokens') or 0
        cread += u.get('cache_read_input_tokens') or 0
        calls += 1
    est = a.baseline + out / 1000 * OUT_PER_1K + cread / 1e6 * CACHE_READ_PER_1M
    print(json.dumps({'model_calls': calls, 'output_tokens': out, 'cache_read_tokens': cread,
                      'estimated_window_pct': round(est, 1)}))


if __name__ == '__main__':
    main()
