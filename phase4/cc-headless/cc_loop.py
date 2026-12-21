"""Autonomous CC templates loop: one headless session per new domain, paced on /usage readings.

    caffeinate -is nohup /usr/bin/python3 phase4/cc-headless/cc_loop.py [--model opus] [--parallel N] [--limit N] > phase4/cc-headless/loop/stdout.txt 2>&1 &

Per domain (largest first, from state/phase4.db page counts, minus templated, out-of-scope and finished domains):
1. Screen in Python. No English pages, or mostly bot-check / near-empty pages: skipped without a session.
2. digest.py, then one `claude -p` session (prompts/production.md) writing loop/work/DOMAIN/{template.json,
   fixtures.json, result.md}.
3. Validate the template on 40 pages (loads, no apply errors, rows on some pages). Install it as
   phase4/cc-templates/templates/DOMAIN.json, add the session's fixtures (kit.py add-fixture), save (kit.py save-template),
   commit locally.
4. A worker thread runs domain_run.py run DOMAIN and overnight.py line DOMAIN, one run at a time, then commits the
   status line.

Pacing (PO, 14-OCT: use about 95% of each 5-hour window and of the week, weekly use spread to the reset;
PO, 17-OCT: week target 99%, pace line +3%, both in loop/pace.json):
- /usage is read before every session (`claude -p /usage`, a local command, no model tokens);
- --parallel N session slots (default 3). A slot starts a session only if window % + (sessions in flight + 1) x the
  measured cost of one session stays below WINDOW_STOP %. The cost is the median window delta per session over the last
  10 sessions (window points divided by the time-weighted mean of sessions in flight during that session),
  SESSION_PCT_DEFAULT before any measurement;
- sessions in flight are counted in loop/inflight.json (file lock, per process id), so validator_review.py sessions
  and loop sessions see each other;
- the week: no session starts while week % + (sessions in flight + 1) x the weekly cost of one session reaches
  WEEK_TARGET %, or while week % is above a straight line from the reading at loop start (or at the last weekly reset)
  to WEEK_TARGET % at the weekly reset;
- every wait re-reads /usage after at most MAX_SLEEP seconds, so a plan change or an early reset is seen;
- a session that ends on a usage limit is not recorded: the domain is retried after the next wait.
State: loop/state.json (per domain: status, reason, usage before/after). Log: loop/loop.log. Resumable: finished and
skipped domains are not retried; a saved domain without a finished run is queued again at start.
Never: git push, network fetch, edits to checks.py / apply.py (sessions may only write their work directory).
"""
import argparse
import collections
import datetime as dt
import fcntl
import html as _html
import os
import json
import queue
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CT = ROOT / 'phase4/cc-templates'
sys.path.insert(0, str(CT))
import apply as ap  # noqa: E402
import domain_run as dr  # noqa: E402
import overnight as on  # noqa: E402

PY = '/usr/bin/python3'
LOOP = HERE / 'loop'
STATE = LOOP / 'state.json'
WINDOW_STOP = 95          # % of the 5-hour window (PO, 14-OCT: about 95%); sessions in flight are added as a margin
SESSION_PCT_DEFAULT = 5   # window % per session before measurement (old plan, 14-OCT: 4-10 per session)
WEEK_PCT_DEFAULT = 1      # week % per session before measurement
FIX_SHARE = 0.10          # template-fixable non-Cat1 pages / recipe pages that start one fix session (PO, 16-OCT: low Cat1 is not left)
FIX_MIN_PAGES = 30        # fewer template-fixable pages than this: no fix session
FIX_SINCE = 0             # only domains whose last run finished after this time (fix_round.py --since)
FIX_SAMPLE = 150          # pages the fix gate applies the old and the new template to
USAGE_FAILS_MAX = 3       # failed /usage reads in a row (10 min apart) before pacing on the last good reading
_LAST_USAGE = None
MAX_SLEEP = 900           # longest sleep between /usage readings, seconds
LIMIT_TEXT = re.compile(r'usage limit|rate limit|limit reached|hit your limit|out of extra usage', re.I)
WEEK_TARGET = 99          # % of the week at the weekly reset (PO, 17-OCT: 99%, was 95%)
WEEK_PACE_MARGIN = 3      # % above the straight pace line still allowed (PO, 17-OCT)
PACE = Path(__file__).resolve().parent / 'loop' / 'pace.json'   # overrides both, read at every check (no restart)


def pace():
    """(week target %, pace margin %) from loop/pace.json when present, else the constants."""
    try:
        d = json.loads(PACE.read_text())
        return float(d.get('week_target', WEEK_TARGET)), float(d.get('pace_margin', WEEK_PACE_MARGIN))
    except (OSError, ValueError):
        return WEEK_TARGET, WEEK_PACE_MARGIN
MIN_PAGES = 50            # domains below this get no template session (PO, 3-NOV; was 103, PO, 14-OCT)
OUT_OF_SCOPE = re.compile(r'(^|\.)tastelist\.|(^|\.)cookbooks\.com$')
BOT_TITLE = re.compile(r'checkpoint|client challenge|just a moment|attention required|access denied|captcha', re.I)
GIT_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()   # state.json and the in-memory state dict
RUN_SLOTS = 4              # domain_run.py runs at once (H-15, 18-OCT: 2 starved new domains behind the reruns)
KIT_LOCK = threading.Lock()     # kit.py writes state/cc-templates.db: one install at a time


def log(msg):
    line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'
    print(line, flush=True)
    with open(LOOP / 'loop.log', 'a') as f:
        f.write(line + '\n')


_LOADED = {}   # state.json as this process last read or wrote it


def load_state():
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    _LOADED.clear()
    _LOADED.update(json.loads(json.dumps(st)))
    return st


def save_state(st):
    """Write st, first taking what another process (cc_loop.py and fix_round.py at once, PO 21-OCT) wrote since this one
    loaded: '_fix' records by their 'at', and every other record this process has not changed since it last read or
    wrote the file."""
    try:
        disk = json.loads(STATE.read_text()) if STATE.exists() else {}
    except ValueError:
        disk = {}
    mine = st.setdefault('_fix', {})
    for d, rec in disk.get('_fix', {}).items():
        if d not in mine or rec.get('at', '') > mine[d].get('at', ''):
            mine[d] = rec
    for k, v in disk.items():
        if k != '_fix' and (k not in st or st[k] == _LOADED.get(k)):
            st[k] = v
    tmp = STATE.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(st, indent=1))
    tmp.replace(STATE)
    _LOADED.clear()
    _LOADED.update(json.loads(json.dumps(st)))


# ---------- usage ----------

def _parse_reset(text):
    """'Oct 14 at 11:59am' -> datetime (local), this year or next."""
    m = re.match(r'(\w{3}) (\d+) at (\d+)(?::(\d+))?(am|pm)', text.strip())
    if not m:
        return None
    mon, day, hh, mm, ap_ = m.groups()
    hh = int(hh) % 12 + (12 if ap_ == 'pm' else 0)
    now = dt.datetime.now()
    d = dt.datetime.strptime(f'{mon} {day} {now.year}', '%b %d %Y').replace(hour=hh, minute=int(mm or 0))
    return d if d > now - dt.timedelta(days=1) else d.replace(year=now.year + 1)


def usage():
    """(window %, window reset, week %, week reset) from `claude -p /usage`; None on failure."""
    try:
        p = subprocess.run(['claude', '-p', '/usage', '--output-format', 'json', '--strict-mcp-config',
                            '--no-session-persistence'], cwd='/private/tmp', capture_output=True, text=True, timeout=120)
        r = json.loads(p.stdout)['result']
        return parse_usage(r)
    except Exception as e:   # pacing falls back to a wait
        log(f'usage read failed: {type(e).__name__}: {e}')
        return None


def parse_usage(r):
    """/usage text -> (window %, window reset, week %, week reset). With no active window /usage prints no reset
    time (14-OCT 15:12: 52 hours of failed reads); a missing reset reads as None. Raises ValueError with the raw
    text when a percentage line is missing."""
    s = re.search(r'Current session: (\d+)% used(?: · resets (.+?) \()?', r)
    w = re.search(r'Current week \(all models\): (\d+)% used(?: · resets (.+?) \()?', r)
    if not w:
        raise ValueError(f'unparsed /usage text: {r[:300]!r}')
    if not s:   # no session line: no active window, nothing used
        log(f'/usage has no session line, read as 0%: {r[:300]!r}')
    return (int(s.group(1)) if s else 0, _parse_reset(s.group(2)) if s and s.group(2) else None,
            int(w.group(1)), _parse_reset(w.group(2)) if w.group(2) else None)


INFLIGHT = LOOP / 'inflight.json'


def _inflight(fn):
    """Run fn(data) on loop/inflight.json under an exclusive file lock; drops entries of dead processes.
    data: {'pids': {pid: sessions}, 'area': session-seconds, 'last': time}. Returns fn's result."""
    LOOP.mkdir(exist_ok=True)
    with open(LOOP / 'inflight.lock', 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            d = json.loads(INFLIGHT.read_text())
        except (OSError, ValueError):
            d = {'pids': {}, 'area': 0.0, 'last': time.time()}
        for pid in list(d['pids']):
            try:
                os.kill(int(pid), 0)
            except OSError:
                del d['pids'][pid]
        now = time.time()
        d['area'] += sum(d['pids'].values()) * (now - d['last'])
        d['last'] = now
        out = fn(d)
        tmp = INFLIGHT.with_suffix('.tmp')
        tmp.write_text(json.dumps(d))
        tmp.replace(INFLIGHT)
        return out


def in_flight():
    """Sessions running now, in every process that counts them."""
    return _inflight(lambda d: sum(d['pids'].values()))


def session_begin(expect=None):
    """Count one more session. With `expect`, only if the count is still `expect`. Returns (ok, area)."""
    def f(d):
        if expect is not None and sum(d['pids'].values()) != expect:
            return False, d['area']
        pid = str(os.getpid())
        d['pids'][pid] = d['pids'].get(pid, 0) + 1
        return True, d['area']
    return _inflight(f)


def session_end():
    """Count one session fewer. Returns the session-seconds area so far."""
    def f(d):
        pid = str(os.getpid())
        d['pids'][pid] = max(0, d['pids'].get(pid, 0) - 1)
        return d['area']
    return _inflight(f)


def _median_cost(st, key, default):
    xs = [v[key] for v in st.values() if isinstance(v, dict) and v.get(key) is not None][-10:]
    xs.sort()
    return max(0.2, xs[len(xs) // 2]) if xs else default


def session_cost(st):
    """Median window % per session over the last 10 measured sessions; SESSION_PCT_DEFAULT before any."""
    return max(1.0, _median_cost(st, 'window_per_session', SESSION_PCT_DEFAULT))


def week_cost(st):
    """Median week % per session over the last 10 measured sessions; WEEK_PCT_DEFAULT before any."""
    return _median_cost(st, 'week_per_session', WEEK_PCT_DEFAULT)


def _sleep_until(ts, floor=60):
    time.sleep(min(MAX_SLEEP, max(floor, ts - time.time())))


class WeekCapReached(Exception):
    """The weekly cap (loop/pace.json week_target) is reached. The run ends instead of sleeping until the weekly
    reset: a process left waiting for days started sessions again after the reset (H-27, PO 20-OCT)."""


def wait_for_budget(st, persist=True):
    """Block until one more session may start next to the sessions in flight (loop/inflight.json).
    Returns (usage reading, sessions in flight at that reading). persist=False: never write state.json (another
    process owns it)."""
    global _LAST_USAGE
    fails = 0
    while True:
        u = usage()
        if u is None:
            fails += 1
            if fails < USAGE_FAILS_MAX:
                time.sleep(600)
                continue
            # 14-OCT: failed reads with no limit kept the loop idle 52 hours. A session opens a window, and a session
            # that hits a usage limit is retried, so starting one on the last good weekly reading is safe.
            week0 = _LAST_USAGE[2] if _LAST_USAGE else 0
            log(f'{fails} usage reads failed in a row: reading the window as 0%, week as {week0}%')
            u = (0, None, week0, _LAST_USAGE[3] if _LAST_USAGE else None)
        else:
            _LAST_USAGE = u
        fails = 0
        win, win_reset, week, week_reset = u
        with STATE_LOCK:
            base = st.setdefault('_week_base', {})
            if base.get('reset') != str(week_reset):   # first reading, or the week was reset
                base.update(reset=str(week_reset), pct=week, at=time.time())
                if persist:
                    save_state(st)
            cost, wcost = session_cost(st), week_cost(st)
        busy = in_flight()
        span = max(week_reset.timestamp() - base['at'], 1) if week_reset else 1
        target, margin = pace()
        allowed = base['pct'] + (target - base['pct']) * min(1, (time.time() - base['at']) / span) + margin
        need = win + (busy + 1) * cost
        wneed = week + (busy + 1) * wcost
        if wneed >= target:
            log(f'week {week}% + {busy + 1} x {wcost:.1f}% >= {target}%: weekly cap reached, run ends (no wait for the reset {week_reset})')
            raise WeekCapReached(f'week {week}% + {busy + 1} x {wcost:.1f}% >= {target}%')
        elif need >= WINDOW_STOP:
            if busy:   # a running session may finish first; re-check soon
                time.sleep(120)
                continue
            log(f'window {win}% + {cost:.1f}% per session >= {WINDOW_STOP}%: waiting for the reset {win_reset}')
            _sleep_until(win_reset.timestamp() + 120 if win_reset else time.time() + 1800)
        elif week > allowed:   # the pace line is a soft target: no in-flight margin (it blocked every start after a weekly reset)
            log(f'week {week}% above the pace line {allowed:.1f}%: sleeping 15 min')
            time.sleep(900)
        else:
            return u, busy


# ---------- domains ----------

def candidates(st):
    with dr.ro(ROOT / 'state/phase4.db') as c:
        rows = c.execute('SELECT domain, COUNT(*) n FROM page WHERE missing=0 GROUP BY domain').fetchall()
    counts = {}
    for d, n in rows:
        d = re.sub(r'^www\.', '', d or '')
        counts[d] = counts.get(d, 0) + n
    with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        done = {r[0] for r in db.execute('SELECT DISTINCT domain FROM template_version')}
    skipped = set(re.findall(r'^- ([a-z0-9.-]+\.[a-z]+) \(', (ROOT / 'reports/phase4/cc-templates/OVERNIGHT-STATUS.md').read_text(), re.M))
    out = [d for d, n in sorted(counts.items(), key=lambda x: -x[1])
           if n >= MIN_PAGES and d not in done and d not in skipped and d not in st and not OUT_OF_SCOPE.search(d)]
    seeds = [d for d in sorted(seed_domains(), key=lambda x: -counts.get(x, 0))   # PO priority list first, any size
             if counts.get(d, 0) > 0 and d not in done and d not in skipped and d not in st and not OUT_OF_SCOPE.search(d)]
    return seeds + [d for d in out if d not in seeds]


def seed_domains():
    """PO-named recipe sites (input/seed-domains-po-17SEP2026.txt), as bare domains."""
    out = []
    for line in (ROOT / 'input/seed-domains-po-17SEP2026.txt').read_text().splitlines():
        line = line.strip().lower()
        if line and not line.startswith('#'):
            d = re.sub(r'^www\.', '', re.sub(r'^https?://', '', line).split('/')[0])
            if d not in out:
                out.append(d)
    return out


def screen(domain, floor=MIN_PAGES):
    """(ok, reason, pages) without a model."""
    ps = dr.pages_for(domain, None)
    if len(ps) < floor:
        return False, f'{len(ps)} English pages (< {floor})', len(ps)
    bot = sum(bool(BOT_TITLE.search(p.get('title') or '')) for p in ps)
    thin = sum((p['visible_chars'] or 0) < 500 for p in ps)
    if bot > 0.8 * len(ps):
        return False, f'bot-check titles on {bot} of {len(ps)} pages', len(ps)
    if thin > 0.9 * len(ps):
        return False, f'visible_chars < 500 on {thin} of {len(ps)} pages', len(ps)
    return True, '', len(ps)


# ---------- session ----------

def run_session(domain, model, timeout, work=None, prompt=None):
    work = work or LOOP / 'work' / domain
    work.mkdir(parents=True, exist_ok=True)
    rel = work.relative_to(ROOT)
    if prompt is None:
        example = json.loads((CT / 'templates/pcosmealplanner.com.json').read_text())
        example.pop('notes', None)
        prompt = (HERE / 'prompts/production.md').read_text().replace('{EXAMPLE}', json.dumps(example, indent=1))
    prompt = prompt.replace('{DOMAIN}', domain).replace('{TRIAL}', str(rel))
    a = f'/{work}/**'
    cmd = ['claude', '-p', prompt, '--model', model, '--output-format', 'json', '--permission-mode', 'dontAsk',
           '--strict-mcp-config', '--no-session-persistence',
           '--allowedTools', 'Bash(/usr/bin/python3 phase4/cc-headless/tool.py *)', f'Write({a})', f'Edit({a})',
           f'Read({a})', f'Read(/{HERE}/digest/**)',
           '--disallowedTools', 'Grep', 'Glob', 'WebFetch', 'WebSearch', 'Agent', 'Task',
           f'Read(/{ROOT}/state/**)', f'Read(/{ROOT}/tasks/**)', 'Read(//private/tmp/**)', f'Read(/{Path.home()}/.claude/**)']
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        out, err, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired:
        out, err, code = '', 'timeout', -9
    try:
        res = json.loads(out)
    except ValueError:
        res = {'unparsed_stdout': out[-4000:]}
    res.update(_wall_s=round(time.time() - t0, 1), _exit=code, _model_alias=model)
    (work / 'session.json').write_text(json.dumps(res, indent=1))
    (work / 'stderr.txt').write_text(err[-20000:])
    return work, res


def validate(domain, work):
    try:
        t = json.loads((work / 'template.json').read_text())
    except (OSError, ValueError) as e:
        return None, f'template missing or invalid: {type(e).__name__}'
    t['domain'], t['version'] = domain, 1
    ps = dr.pages_for(domain, None)
    random.seed(3)
    errs, rows = 0, 0
    for p in random.sample(ps, min(40, len(ps))):
        p['html_sha256'] = None
        try:
            rows += bool(ap.apply(p, t)['fields']['ingredients'])
        except Exception:   # counted
            errs += 1
    if errs:
        return None, f'apply errors on {errs} of 40 pages'
    if not rows:
        return None, 'no ingredient rows on 40 sampled pages'
    return t, f'rows on {rows} of 40 validation pages'


def kit(*args):
    p = subprocess.run([PY, str(CT / 'kit.py'), *args], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def install(domain, work, t, model):
    with KIT_LOCK:
        return _install(domain, work, t, model)


def _install(domain, work, t, model):
    path = CT / 'templates' / f'{domain}.json'
    path.write_text(json.dumps(t, indent=1, ensure_ascii=False))
    added = 0
    try:
        fx = json.loads((work / 'fixtures.json').read_text())
    except (OSError, ValueError):
        fx = []
    for f in fx[:8]:
        code, out = kit('add-fixture', domain, f['url'], *f['fields'], '--reason', f.get('reason', 'headless session'))
        added += code == 0
    ev = [f['url'] for f in fx[:3]]
    for _ in range(5):   # dietghar.com, 14-OCT: one 'database is locked' became a permanent save_failed
        code, out = kit('save-template', domain, '--reason', f'headless {model} v1 (cc_loop)', *(['--evidence', *ev] if ev else []))
        if code == 0 or 'database is locked' not in out:
            break
        time.sleep(60)
    return code == 0, f'fixtures added {added}; {out.splitlines()[-1] if out else ""}'


def git_commit(paths, force_paths, msg):
    with GIT_LOCK:
        subprocess.run(['git', 'add', *map(str, paths)], cwd=ROOT, capture_output=True)
        if force_paths:
            subprocess.run(['git', 'add', '-f', *map(str, force_paths)], cwd=ROOT, capture_output=True)
        for _ in range(10):   # another process may hold .git/index.lock
            p = subprocess.run(['git', 'commit', '-q', '-m', msg + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'],
                               cwd=ROOT, capture_output=True, text=True)
            if 'index.lock' not in p.stdout + p.stderr:
                break
            time.sleep(3)
            subprocess.run(['git', 'add', *map(str, paths)], cwd=ROOT, capture_output=True)
        if p.returncode and 'nothing to commit' not in p.stdout + p.stderr:
            log(f'git commit failed ({msg}): {(p.stdout + p.stderr).strip()[-300:]}')
        return p.returncode == 0


# ---------- fix round ----------

_FIX_CACHE = {}   # domain -> (last_run, (recipe pages, fixable failures, {cause: [urls]}))


def fix_failures(domain):
    """(recipe pages, template-fixable non-Cat1 pages, {cause: [urls]}) of the domain's current run. Method-check and
    name failures are not template-fixable here."""
    with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        rows = db.execute('SELECT url, level, checks_json FROM current_page WHERE domain=?', (domain,)).fetchall()
    gone = dr.redirected(domain)   # SSOT G-14: runs before 18-OCT still hold redirected URLs
    rows = [r for r in rows if r[0] not in gone]
    n, causes = 0, collections.defaultdict(list)
    for u, level, cj in rows:
        if level == 'none_no_recipe':
            continue
        n += 1
        c = json.loads(cj or '{}')
        if level in on.CAT1:
            if level == '1':   # a Cat2 field the page shows that the template missed or took wrong (PO, 17-OCT)
                for k in ('author', 'servings', 'image_credit'):
                    if c.get(k) in ('missed', 'bad_shape'):
                        causes[f'Cat2 {k} {c[k]}'].append(u)
            if level != '1-2-3':   # a Cat3 field the page shows and the template did not take
                for k in ('category_cuisine', 'image_alt', 'times'):
                    if c.get(k) == 'missed':
                        causes[f'Cat3 {k} missed (shown on the page)'].append(u)
            continue
        w = on.why_not_cat1(c)
        if not w.startswith(('method check', 'name')):
            causes[w].append(u)
    for c, us in author_gaps(domain, {u for u, lvl, _ in rows if lvl in on.CAT1} - gone).items():
        causes[c] += us
    return n, len({u for us in causes.values() for u in us}), dict(causes)


SITE_WORDS = re.compile(r'\b(team|editorial|editors?|test kitchen|staff|kitchen)\b', re.I)


_PATHS = {}


def _visible_text(domain, url):
    """Lower-cased page text outside scripts, styles and tags, whitespace collapsed; '' when the page is not on disk.
    A JSON-LD author the page never prints (mydailymoment.com 'mdmadmin', a WordPress account) is not a gap (H-19)."""
    if domain not in _PATHS:
        _PATHS.clear()
        _PATHS[domain] = {p['url']: p['path'] for p in dr.pages_for(domain, None)}
    path = _PATHS[domain].get(url)
    if not path:
        return ''
    import gzip
    h = gzip.open(path).read().decode('utf-8', 'replace')
    h = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', h)
    h = re.sub(r'(?s)<[^>]+>', ' ', h)
    import html as _html
    return ' '.join(_html.unescape(h).split()).lower()


def author_gaps(domain, urls):
    """Cat1 pages whose authors the page prints and the template misses (H-10, G-11): a JSON-LD author not in
    author_name (site, team and editorial names aside). recipe_source / recipe_book are Cat3 and not a fix-session cause
    (PO 20-OCT)."""
    out = collections.defaultdict(list)
    if not urls:
        return out
    site = domain.split('.')[0].replace('-', '')
    with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        run = db.execute('SELECT last_run FROM domain WHERE domain=?', (domain,)).fetchone()
        if not run:
            return out
        fields = collections.defaultdict(dict)
        for u, f, st, v in db.execute("SELECT url, field, state, value_json FROM field WHERE run_id=? AND field IN "
                                      "('author_name','recipe_source','recipe_book')", (run[0],)):
            fields[u][f] = (st, v)
    with dr.ro(ROOT / 'state/phase4.db') as c:
        ld = dict(c.execute("SELECT url, ld_author FROM page WHERE domain IN (?,?) AND ld_author IS NOT NULL AND ld_author != ''",
                            (domain, 'www.' + domain)))
    for u in urls:
        st, v = fields[u].get('author_name', (None, None))
        cap = ' | '.join(x for x in (json.loads(v) if v else []) if isinstance(x, str)) if v and v.startswith('[') else (json.loads(v) if v else '')
        cap = str(cap or '').lower()
        names = []
        try:
            a = json.loads(ld[u]) if u in ld and ld[u][:1] in '[{"' else ld.get(u)
        except ValueError:
            a = ld.get(u)
        for x in (a if isinstance(a, list) else [a] if a else []):
            n = x.get('name') if isinstance(x, dict) else x
            if isinstance(n, str) and n.strip() and site not in n.lower().replace(' ', '') and not SITE_WORDS.search(n):
                names.append(' '.join(_html.unescape(n).split()))   # 'O&#039;Meara' as printed
        missing = [n for n in names if n.lower() not in cap]
        if missing and any(n.lower() in _visible_text(domain, u) for n in missing):
            out['Cat2 authors incomplete (JSON-LD names an author not captured)'].append(u)
    return out


def fix_next(st, claimed):
    """Next domain for a fix session: one round per domain, the most template-fixable pages first; None if none."""
    done = st.get('_fix', {})
    with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        runs = db.execute('SELECT d.domain, d.last_run FROM domain d JOIN run r ON r.run_id = d.last_run '
                          'WHERE r.finished_at >= ?', (FIX_SINCE,)).fetchall()
    best = None
    for d, run in runs:
        if d in done or d in claimed or (isinstance(st.get(d), dict) and st[d].get('status') not in (None, 'run_done')):
            continue
        if _FIX_CACHE.get(d, (None,))[0] != run:
            _FIX_CACHE[d] = (run, fix_failures(d))
        n, k, causes = _FIX_CACHE[d][1]
        if n and k > FIX_SHARE * n and k >= FIX_MIN_PAGES and (best is None or k > best[2]):
            best = (d, n, k, causes)
    return best


def cat1_on_sample(domain, t):
    """(Cat1 pages, 1-2 pages, 1-2-3 pages, errors) of template t on FIX_SAMPLE fixed random pages, with domain_run's checks."""
    import tool
    ps = dr.pages_for(domain, None)
    random.seed(16)
    c1 = c2 = c3 = errs = 0
    rows, pages = {}, {}
    for p in random.sample(ps, min(FIX_SAMPLE, len(ps))):
        p['html_sha256'] = None
        r = tool._one((p, t))
        pages[p['url']] = r
        errs += 'err' in r
        c1 += r.get('level') in on.CAT1
        c2 += r.get('level') in ('1-2', '1-2-3')
        c3 += r.get('level') == '1-2-3'
        if 'err' not in r:
            try:
                rows[p['url']] = [x['text'] for x in tool.ap.apply(dict(p, split='full'), t)['fields']['ingredients']]
            except Exception:
                pass
    cat1_on_sample.rows = rows   # read by fix_install for the row-loss check
    cat1_on_sample.pages = pages   # read by field_gain
    return c1, c2, c3, errs


RANK = {'unqualified': 0, '1': 1, '1-2': 2, '1-2-3': 3}
CHECK_OK = {'captured', 'agrees_jsonld', 'absent_confirmed', 'site_name', 'not_found'}


def _names(v):
    return {x.strip().lower() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str) and x.strip()}


def _kept(old, new):
    """Every old name is in the new list, or is a new name plus a location ('pam thompson, girard, illinois' is kept
    by 'pam thompson', PO 19-OCT: no locations)."""
    return all(o in new or any(o.startswith(n + ',') for n in new) for o in old)


def field_gain(old, new):
    """(gains, losses) of a fix that raises no level (PO 18-OCT: "fixes need to be kept if they get the job done").
    A loss: a page drops a level, or a field check goes from passing to failing. A gain: a field check goes from failing
    to passing, or the page's authors grow while every old author is kept (G-11: every author the page prints). An old
    author the new recipe_source or recipe_book contains, or that contains it, is kept ("recipe and photo kindly provided
    by butterball foodservice" -> recipe_source "Butterball Foodservice", eatturkey.org 20-OCT)."""
    gains, losses = [], []
    for u, a in old.items():
        b = new.get(u)
        if not b or 'err' in a or 'err' in b:
            continue
        if RANK.get(b['level'], -1) < RANK.get(a['level'], -1):
            losses.append(f'{u} level {a["level"]} -> {b["level"]}')
            continue
        import tool
        for k in tool.FIELD_CHECKS:
            x, y = a['checks'].get(k), b['checks'].get(k)
            if x in CHECK_OK and y not in CHECK_OK:
                losses.append(f'{u} {k} {x} -> {y}')
            elif x not in CHECK_OK and y in CHECK_OK:
                gains.append(f'{u} {k} {x} -> {y}')
        na, nb = _names(a['f']['author_name']), _names(b['f']['author_name'])
        moved = _names(b['f'].get('recipe_source')) | _names(b['f'].get('recipe_book'))
        gone = {o for o in na if not _kept({o}, nb)}
        gone = {o for o in gone if not any(s in o or o in s for s in moved)}   # credit moved to recipe_source / recipe_book (PO go 20-OCT)
        if gone:
            losses.append(f'{u} authors lost {sorted(gone)[:3]}')
        elif len(nb) > len(na) and b['checks'].get('author') in CHECK_OK:
            gains.append(f'{u} authors {len(na)} -> {len(nb)}')
        for k in ('recipe_source', 'recipe_book'):   # new fields of 19-OCT: filled where the old template had nothing
            if not a['f'].get(k) and b['f'].get(k):
                gains.append(f'{u} {k} filled')
            elif a['f'].get(k) and not b['f'].get(k):
                losses.append(f'{u} {k} lost')
    return gains, losses


def fix_install(domain, work, model):
    """Keep the fix session's template only if it loads, beats the saved one on the sample and passes the fixtures.
    Returns (status, reason)."""
    try:
        t = json.loads((work / 'template.json').read_text())
    except (OSError, ValueError) as e:
        return 'fix_failed', f'template missing or invalid: {type(e).__name__}'
    path = dr.template_for(domain)
    old_raw = path.read_text()
    old = json.loads(old_raw)
    o1, o2, o3, oe = cat1_on_sample(domain, old)
    old_rows, old_pages = cat1_on_sample.rows, cat1_on_sample.pages
    n1, n2, n3, ne = cat1_on_sample(domain, t)
    import regate
    lost = regate.rows_lost(old_rows, cat1_on_sample.rows)   # amount-led rows the old template took and the new drops
    ne = max(0, ne - oe)   # pages the old template also fails on (e.g. HTML the parser rejects) are not the fix's errors
    gain = f'Cat1 {o1} -> {n1}, 1-2 {o2} -> {n2}, 1-2-3 {o3} -> {n3} on {FIX_SAMPLE} sample pages'
    gains, losses = field_gain(old_pages, cat1_on_sample.pages)
    if (n1, n2, n3) <= (o1, o2, o3) and not ne and not lost and gains and not losses:
        gain += f'; field gains on the sample: {len(gains)}, e.g. {gains[0]}'   # kept on field gains (PO 18-OCT)
    elif ne or lost or (n1, n2, n3) <= (o1, o2, o3):   # Cat1 first, then 1-2, then 1-2-3
        return 'fix_rejected', (f'{gain}, errors {ne}, rows lost on {len(lost)} pages, field gains {len(gains)}, '
                                f'losses {len(losses)}{" (e.g. " + losses[0] + ")" if losses else ""}')
    # The sample may lack the pages the fix targets: re-test on them too before saving (18-OCT)
    v = regate.verdict(domain)
    if v['down'] or v['rows_lost'] or v['errors']:
        return 'fix_rejected', (f"{gain}; re-test on target pages: {v['down']} down, rows lost on {v['rows_lost']}, "
                                f"errors {v['errors']}")
    with KIT_LOCK:
        with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
            last = db.execute('SELECT MAX(version) FROM template_version WHERE domain=?', (domain,)).fetchone()[0] or 0
        t['domain'], t['version'] = domain, last + 1
        path.write_text(json.dumps(t, indent=1, ensure_ascii=False))
        try:
            fx = json.loads((work / 'fixtures.json').read_text())
        except (OSError, ValueError):
            fx = []
        for f in fx[:4]:
            kit('add-fixture', domain, f['url'], *f['fields'], '--reason', f.get('reason', 'headless fix session'))
        for _ in range(5):
            code, out = kit('save-template', domain, '--reason', f'headless {model} fix round v{last + 1} (cc_loop)')
            if code == 0 or 'database is locked' not in out:
                break
            time.sleep(60)
        if code and 'fixture' in (out or ''):   # a fixture holding fewer authors than the page prints (G-11)
            import kit as K
            with sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
                _, fails = K.run_fixtures(db, domain, t)
            if fails and all(f == 'author_name' and _kept(_names(exp), _names(got)) for _, f, exp, got in fails):
                for u, f, _, _ in fails:
                    kit('add-fixture', domain, u, f, '--reason', 'fix: every author the page prints (G-11, PO 19-OCT)')
                code, out = kit('save-template', domain, '--reason', f'headless {model} fix round v{last + 1} (cc_loop)')
        if code:
            path.write_text(old_raw)   # the saved version stays in use
            return 'fix_rejected', f'{gain}; not saved: {out.splitlines()[-1] if out else code}'
    return 'fix_saved', f'{gain}; v{last + 1}'


def fix_session(slot, st, q, a, d, n, info):
    """One fix session on domain d after its full run. info: (fixable pages, {cause: [urls]})."""
    k, causes = info
    failures = '\n'.join(f'- `{c}`: {len(us)} pages, e.g. ' + ', '.join(us[:5])
                          for c, us in sorted(causes.items(), key=lambda x: -len(x[1])))
    prompt = ((HERE / 'prompts/fix.md').read_text().replace('{PAGES}', str(n)).replace('{FAILURES}', failures))
    work = LOOP / 'work' / f'{d}.fix'
    prev = (work / 'template.json').read_text() if getattr(a, 'start_from_fix', False) and (work / 'template.json').exists() else None
    if prev:   # a follow-up repairs the previous fix template (17-OCT: starting from the saved one lost its gains)
        (LOOP / 'work' / f'{d}.fix.prev.json').write_text(prev)
    hist = LOOP / 'work' / f'{d}.fix-history'   # every session's template is kept (PO 19-OCT: stop losing work)
    if (work / 'template.json').exists():
        hist.mkdir(parents=True, exist_ok=True)
        shutil.copy(work / 'template.json', hist / f"{time.strftime('%Y%m%d-%H%M%S')}.json")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    if prev:
        (work / 'template.json').write_text(prev)
    else:
        shutil.copy(dr.template_for(d), work / 'template.json')
    u0, area0, t0 = _begin(st)
    try:
        work, res = run_session(d, a.model, a.timeout, work=work, prompt=prompt)
    finally:
        area1 = session_end()
    u1 = usage()
    status, why = fix_install(d, work, a.model)
    rec = {'status': status, 'reason': why, 'pages': n, 'fixable': k, 'turns': res.get('num_turns'),
           'usage_before': u0[::2], 'usage_after': u1[::2] if u1 else None, 'at': time.strftime('%Y-%m-%d %H:%M')}
    with STATE_LOCK:
        st.setdefault('_fix', {})[d] = rec
        save_state(st)
    log(f'{d}: {status} ({why}; fixable {k} of {n} pages) usage {rec["usage_before"]} -> {rec["usage_after"]} '
        f'turns {rec["turns"]} (slot {slot})')
    paths = [work / x for x in ('template.json', 'fixtures.json', 'result.md', 'session.json') if (work / x).exists()]
    paths.append(LOOP / 'state.json')
    if status == 'fix_saved':
        paths.append(dr.template_for(d))
        q.put((d, f'headless {a.model} fix round; window {rec["usage_before"][0]}->{(rec["usage_after"] or ["?"])[0]}%'))
    git_commit(paths, [], f'CC headless loop: {d} {status}')


# ---------- run worker ----------

def run_worker(q, st):
    while True:
        domain, note = q.get()
        try:
            _run_one(domain, note, st)
        except Exception as e:   # one domain's error never stops the worker
            log(f'{domain}: run worker error: {type(e).__name__}: {e}')
        finally:
            q.task_done()


def _run_one(domain, note, st):
    waited = 0
    # At most RUN_SLOTS domain runs at once (17-OCT: with one slot, rerun_all.sh starts its next run before a waiting
    # fix-round run sees the gap, so kept fixes waited hours and blocked the next fix sessions).
    while len(subprocess.run(['pgrep', '-f', 'domain_run.py run'], capture_output=True).stdout.split()) >= RUN_SLOTS:
        time.sleep(30)
        waited += 30
        if waited % 3600 == 0:
            log(f'{domain}: run waiting {waited // 3600} h for another domain_run.py to end')
    steps = [([PY, 'domain_run.py', 'run', domain, '--workers', '4'], 'domain_run'),
             ([PY, 'overnight.py', 'line', domain, '--usage', note], 'overnight line')]
    for cmd, name in steps:
        p = subprocess.run(cmd, cwd=CT, capture_output=True, text=True)
        if p.returncode:
            log(f'{domain}: {name} failed (exit {p.returncode}): {(p.stdout + p.stderr).strip()[-300:]}')
            with STATE_LOCK:
                if domain in st:
                    st[domain]['status'] = 'run_failed'
                save_state(st)
            return
    with STATE_LOCK:
        if domain in st:
            st[domain]['status'] = 'run_done'
        save_state(st)
    subprocess.run([PY, str(HERE / 'summary.py')], cwd=ROOT, capture_output=True)
    git_commit([LOOP / 'state.json', HERE / 'SUMMARY.md'], [ROOT / 'reports/phase4/cc-templates/OVERNIGHT-STATUS.md', ROOT / 'reports/phase4/cc-templates/no-recipe'],
               f'CC headless loop: {domain} full run and status line')
    log(f'{domain}: run done')


class Slots:
    """Domain claims and the count of sessions in flight, shared by the session threads."""
    def __init__(self, templates_only=False, domains=None):
        self.lock, self.claimed, self.started, self.stop = threading.Lock(), set(), 0, False
        self.stop_reason = ''  # 'session_limit' | 'week_cap' | set by claim/session paths
        # --templates-only / --domains (PO 20-OCT): a run for named new templates must not start fix sessions
        self.templates_only, self.domains = templates_only, domains

    def claim(self, st):
        """Next domain to run a session on, screened; None when none are left."""
        while True:
            with self.lock:
                if self.stop:
                    return None
                with STATE_LOCK:
                    fx = None if self.templates_only else fix_next(st, self.claimed)
                if fx:
                    self.claimed.add(fx[0])
                    return fx[0], fx[1], 'fix', fx[2:]
                with STATE_LOCK:
                    cands = [d for d in candidates(st) if d not in self.claimed
                             and (self.domains is None or d in self.domains)]
                if not cands:
                    return None
                d = cands[0]
                self.claimed.add(d)
            ok, reason, n = screen(d, 1 if d in seed_domains() else MIN_PAGES)
            if ok:
                return d, n, 'new', None
            with STATE_LOCK:
                st[d] = {'status': 'skipped_screen', 'reason': reason, 'pages': n}
                save_state(st)
            log(f'{d}: skipped ({reason})')


def session_slot(slot, slots, st, q, a):
    while True:
        try:
            got = slots.claim(st)
        except Exception as e:   # e.g. a locked database: retry, never end the slot
            log(f'slot {slot}: claim error: {type(e).__name__}: {e}')
            time.sleep(300)
            continue
        if got is None:
            return
        d, n, kind, info = got
        try:
            if kind == 'fix':
                fix_session(slot, st, q, a, d, n, info)
                again = False
            else:
                again = one_session(slot, slots, st, q, a, d, n)
        except WeekCapReached:   # the domain is left as it was; every slot stops
            with slots.lock:
                slots.stop = True
                slots.stop_reason = 'week_cap'
                slots.claimed.discard(d)
            return
        except Exception as e:   # one domain's error never stops the slot
            again = False
            log(f'{d}: error in slot {slot}: {type(e).__name__}: {e}')
            with STATE_LOCK:
                st[d] = {'status': 'session_failed', 'reason': f'loop error {type(e).__name__}: {e}'[:300], 'pages': n}
                save_state(st)
        with slots.lock:
            slots.claimed.discard(d)
        if again:
            time.sleep(MAX_SLEEP)


def _begin(st):
    """Wait for budget and count one session in flight. Returns (usage reading, area at start, start time)."""
    while True:
        u0, busy = wait_for_budget(st)
        ok, area0 = session_begin(busy)
        if ok:
            return u0, area0, time.time()


def one_session(slot, slots, st, q, a, d, n):
    """One session on domain d. Returns True when it ended on a usage limit (domain left for a retry)."""
    while True:   # wait for budget; start only if no other session started since the reading
        u0, busy = wait_for_budget(st)
        with slots.lock:
            if a.limit and slots.started >= a.limit:
                return False
            ok, area0 = session_begin(busy)
            if ok:
                slots.started += 1
                if a.limit and slots.started >= a.limit:
                    log(f'limit {a.limit} sessions started')
                    slots.stop = True
                    slots.stop_reason = 'session_limit'
                break
    t0 = time.time()
    try:
        work = LOOP / 'work' / d
        shutil.rmtree(work, ignore_errors=True)   # no files left from an earlier, cut-off session
        dg = subprocess.run([PY, str(HERE / 'digest.py'), d], cwd=ROOT, capture_output=True, text=True)
        if dg.returncode:
            log(f'{d}: digest.py failed (exit {dg.returncode}): {dg.stderr.strip()[-300:]}')
        work, res = run_session(d, a.model, a.timeout)
    finally:
        area1 = session_end()
    mean = max(1.0, (area1 - area0) / max(time.time() - t0, 1))   # time-weighted sessions in flight
    u1 = usage()
    text = json.dumps(res)[-4000:] if (res.get('is_error') or res.get('_exit')) else ''
    if text and LIMIT_TEXT.search(text) and not (work / 'template.json').exists():
        log(f'{d}: session ended on a usage limit (slot {slot}); retried after the next wait')
        return True
    same = u1 and u1[0] >= u0[0]   # False across a window reset
    rec = {'pages': n, 'model': a.model, 'usage_before': u0[::2], 'usage_after': u1[::2] if u1 else None,
           'in_flight_mean': round(mean, 2),
           'window_per_session': round((u1[0] - u0[0]) / mean, 2) if same else None,
           'week_per_session': round((u1[2] - u0[2]) / mean, 2) if same and u1[2] >= u0[2] else None,
           'turns': res.get('num_turns'), 'wall_s': res.get('_wall_s'), 'exit': res.get('_exit'),
           'output_tok': (res.get('usage') or {}).get('output_tokens'),
           'cache_read_tok': (res.get('usage') or {}).get('cache_read_input_tokens')}
    t, why = validate(d, work)
    if t is None:
        rec.update(status='session_failed', reason=why)
    else:
        saved, info = install(d, work, t, a.model)
        rec.update(status='saved' if saved else 'save_failed', reason=f'{why}; {info}')
    with STATE_LOCK:
        st[d] = rec
        save_state(st)
    log(f'{d}: {rec["status"]} ({rec["reason"]}) usage {rec["usage_before"]} -> {rec["usage_after"]} '
        f'turns {rec["turns"]} in flight {mean:.1f} (slot {slot})')
    paths = [work / x for x in ('template.json', 'fixtures.json', 'result.md', 'session.json') if (work / x).exists()]
    paths += [HERE / 'digest' / f'{d}.md', LOOP / 'state.json']
    if rec['status'] == 'saved':
        paths.append(CT / 'templates' / f'{d}.json')
        q.put((d, f'headless {a.model}; window {rec["usage_before"][0]}->{(rec["usage_after"] or ["?"])[0]}%'))
    git_commit(paths, [], f'CC headless loop: {d} {rec["status"]}')
    return False


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('--model', default='opus')
    ap_.add_argument('--parallel', type=int, default=3, help='session slots')
    ap_.add_argument('--limit', type=int, default=0, help='stop after N sessions (0 = no limit)')
    ap_.add_argument('--timeout', type=int, default=1800)
    ap_.add_argument('--templates-only', action='store_true', help='new-domain template sessions only, no fix sessions')
    ap_.add_argument('--domains', nargs='+', help='template sessions on these domains only (implies --templates-only)')
    a = ap_.parse_args()
    LOOP.mkdir(exist_ok=True)
    st, q = load_state(), queue.Queue()
    threading.Thread(target=run_worker, args=(q, st), daemon=True).start()
    for d, v in st.items():
        if isinstance(v, dict) and v.get('status') in ('saved', 'run_failed'):
            q.put((d, f'headless {v.get("model")}; requeued'))
    log(f'loop start model={a.model} parallel={a.parallel}')
    slots = Slots(templates_only=a.templates_only or bool(a.domains), domains=set(a.domains) if a.domains else None)
    threads = []
    for i in range(a.parallel):
        t = threading.Thread(target=session_slot, args=(i + 1, slots, st, q, a))
        t.start()
        threads.append(t)
        time.sleep(5)   # stagger the first /usage readings
    for t in threads:
        t.join()
    if slots.stop:
        reason = slots.stop_reason or 'session_limit_or_week_cap'
        log(f'stopped: {reason} (started {slots.started} sessions)')
    else:
        log('no candidate domains left')
    q.join()
    log('loop end')


if __name__ == '__main__':
    main()
