"""Run a Python program and record the files it opens, imports, connects to, starts, renames and removes, pool workers included.

    PYTHON tools/trace/run_traced.py DIR [--calls LINES.csv] [--coverage CSV] [-I] SCRIPT.py ARGS
    PYTHON tools/trace/run_traced.py DIR [--calls LINES.csv] [--coverage CSV] -m MODULE ARGS
Works with Python 3.9 and 3.13. Read with tools/trace/trace_files.py (files) and tools/line_trace.py (calls).

- Output: one file per process in DIR (created), PID-TIME.jsonl. First row: program, role, interpreter, folder. Then one row per
  different event: audit events open, import, sqlite3.connect, subprocess.Popen, os.remove and os.rename (a file written under a
  temporary name and then renamed would otherwise be missed). A Python file loaded from its __pycache__ copy is recorded as itself.
- Pool workers are fresh processes, so a hook in the main process sees nothing of them. multiprocessing.spawn.get_command_line is
  wrapped, for this process and its workers only, so that a worker installs the same hook before it starts.
- The program starts as without the tracer: with -I the tracer is itself started with -I (it restarts itself when it was not) and
  sys.path gets nothing; without -I, sys.path[0] is the folder of the script, or the working folder for -m.
- --calls and --coverage follow an ingredient line from the place where a step first receives it (ENTRIES) until that function returns:
  every call made in between in files of this repository belongs to that line (sys.setprofile). A named place reached inside another
  one starts no new line, so "1 tsp salt" that is cleaned to "salt" stays "1 tsp salt". No other argument is searched for text.
  - --calls: full rows (arguments, value given back, arguments changed) for the lines of LINES.csv (column "line").
  - --coverage: compact rows, each written once per process: "seen" (a line), and "reached" (a kind of line, a function, one example
    line). The kinds are the column "cases" of that CSV; "no case" for a line without one, "not in the list" for a line that is not there.
  - Both: "no line" once for each function that ran while no line was followed (start-up, and work on a whole recipe).
  --calls and --coverage may be given together.
Not seen: another program started by the target (its name is recorded, it is not traced), a database opened with SQL ATTACH, and
workers of a "fork server" (no pipeline code uses one). A file that was looked for with open and does not exist is recorded too.
"""
import os
import sys

HERE = os.path.abspath(__file__)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
WRITE = os.O_WRONLY | os.O_RDWR


def program_name(cmd):
    """The program of a command, without its other arguments: they can hold passwords."""
    if isinstance(cmd, (str, bytes)):
        return os.path.basename(os.fsdecode(cmd).split(" ")[0])
    parts = [os.fsdecode(c) if isinstance(c, (str, bytes, os.PathLike)) else str(c) for c in cmd]
    if "-m" in parts[:-1]:
        return f"{os.path.basename(parts[0])} -m {parts[parts.index('-m') + 1]}"
    script = next((c for c in parts[1:] if c.endswith((".py", ".sh"))), "")
    return " ".join(x for x in (os.path.basename(parts[0]), script) if x) if parts else ""


def source_of(pyc):
    """The .py file of a compiled copy: in __pycache__ beside it, or below sys.pycache_prefix (Apple's Python 3.9)."""
    folder, name = os.path.split(pyc)
    prefix = getattr(sys, "pycache_prefix", None)
    if prefix and pyc.startswith(prefix.rstrip(os.sep) + os.sep):
        folder = pyc[len(prefix.rstrip(os.sep)):].rsplit(os.sep, 1)[0]
    elif os.path.basename(folder) == "__pycache__":
        folder = os.path.dirname(folder)
    return os.path.join(folder, name.split(".")[0] + ".py")


def loads_code():
    """True when the file is opened by Python's import system or by runpy, not by a program that reads it."""
    f = sys._getframe(1)
    while f and f.f_code.co_filename == OWN:
        f = f.f_back
    return bool(f) and (f.f_code.co_name, f.f_code.co_filename.rsplit(os.sep, 1)[-1].strip("<>")) in LOADERS


OWN = loads_code.__code__.co_filename                         # this file, as Python was given it (may be a relative path)
LOADERS = {("get_data", "frozen importlib._bootstrap_external"), ("get_data", "_bootstrap_external.py"),
           ("_get_code_from_file", "runpy.py"), ("_get_code_from_file", "frozen runpy")}


class Recorder:
    def __init__(self, folder, calls, program, role):
        import _thread
        import json
        import time
        self.folder, self.calls, self.program, self.role = folder, calls, program, role
        self.json, self.time, self.ident = json, time, _thread.get_ident
        self.busy, self.seen, self.pid, self.fd = set(), set(), None, None

    def write(self, row):
        """One row to the file of this process; a forked process gets its own file."""
        if self.pid != os.getpid():
            self.pid, self.seen = os.getpid(), set()
            self.fd = os.open(os.path.join(self.folder, f"{self.pid}-{self.time.time_ns()}.jsonl"), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o644)
            self.write({"ev": "process", "program": self.program, "role": self.role, "pid": self.pid, "parent": os.getppid(),
                        "python": sys.version.split()[0], "isolated": sys.flags.isolated, "cwd": os.getcwd()})
        data = (self.json.dumps(row, ensure_ascii=False, default=str) + "\n").encode("utf-8", "replace")
        while data:
            data = data[os.write(self.fd, data):]

    def once(self, *key):
        if self.pid != os.getpid():
            self.seen = set()
        if key not in self.seen:
            self.seen.add(key)
            self.write(dict(zip(("ev", "path", "how"), key)))

    def hook(self, ev, args):
        if ev not in EVENTS:
            return
        me = self.ident()
        if me in self.busy:                                    # the recorder's own file access
            return
        self.busy.add(me)
        try:
            EVENTS[ev](self, args)
        except Exception as e:                                 # a hook error must never reach the traced program
            try:
                self.write({"ev": "trace error", "path": ev, "how": repr(e)[:200]})
            except Exception:
                pass
        finally:
            self.busy.discard(me)

    def on_open(self, args):
        path, mode, flags = args
        if not isinstance(path, (str, bytes, os.PathLike)):
            return                                             # an open file number
        path = os.path.abspath(os.fsdecode(path))
        if path.startswith(self.folder + os.sep):
            return
        how = "write" if (isinstance(mode, str) and set(mode) & set("wax+")) or (isinstance(flags, int) and flags & WRITE) else "read"
        if ".pyc" in os.path.basename(path):
            if how == "write" or not path.endswith(".pyc"):
                return                                         # Python saves a compiled copy
            path, how = source_of(path), "import"
        elif how == "read" and loads_code():
            how = "import"
        self.once("open", path, how)

    def on_import(self, args):
        if args[1]:                                            # compiled extension: the file is given
            self.once("open", os.path.abspath(os.fsdecode(args[1])), "import")
        self.once("import", args[0], "")

    def on_connect(self, args):
        name = os.fsdecode(args[0]) if isinstance(args[0], (str, bytes, os.PathLike)) else ""
        if name in ("", ":memory:"):
            return
        file, _, options = name.partition("?") if name.startswith("file:") else (name, "", "")
        if file.startswith("file:"):
            from urllib.parse import unquote
            file = unquote(file[5:])
            file = file[2:] if file.startswith("///") else file
        self.once("connect", os.path.abspath(file), "read only" if "mode=ro" in options or "immutable=1" in options else "read and write")

    def on_popen(self, args):
        self.once("start", program_name(args[1] or [args[0]]), "")

    def on_remove(self, args):
        self.once("remove", os.path.abspath(os.fsdecode(args[0])), "")

    def on_rename(self, args):
        if ".pyc" not in os.path.basename(os.fsdecode(args[1])):
            self.once("open", os.path.abspath(os.fsdecode(args[1])), "write")


EVENTS = {"open": Recorder.on_open, "import": Recorder.on_import, "sqlite3.connect": Recorder.on_connect,
          "subprocess.Popen": Recorder.on_popen, "os.remove": Recorder.on_remove, "os.rename": Recorder.on_rename}


# Where a step first receives an ingredient line: (file, function) -> (argument, field of that argument or None).
CAPTURE, KEYS, WRITER = "ingredient-cleanup/capture-v3/", "phase5/optional_line_key_v15.py", "phase5/ingredient_json_write_v15.py"
RAW = "is-raw-cleanup-16DEC2026/"
ENTRIES = {
    ("phase5/line_heading.py", "is_heading"): ("text", None),
    ("phase5/loader_v2.py", "read_line"): ("printed", None),
    ("phase5/line_optional_v15.py", "line_optional"): ("raw", None),
    (KEYS, "line_key"): ("raw", None),
    (KEYS, "record_key"): ("rec", "raw"),
    (CAPTURE + "CC__capture_body_v3_15.py", "build"): ("raw", None),
    (CAPTURE + "leftover_pass_v15.py", "one_food"): ("j", "raw"),
    (CAPTURE + "leftover_pass_v15.py", "several_foods"): ("j", "raw"),
    (WRITER, "line_of"): ("stored", "raw"),
    (WRITER, "check_line"): ("line", "raw"),
    (WRITER, "check_line_v14"): ("line", "raw"),
    (RAW + "is_raw_v4_score.py", "cups"): ("line", "raw"),
    (RAW + "is_raw_v4_food_units.py", "form_of"): ("raw", None),
    (RAW + "is_raw_v5_cascade.py", "first_classes"): ("l", "raw"),
}
NO_CASE, NOT_LISTED = ("no case",), ("not in the list",)


def plain_text(s):
    return " ".join(s.split())


class Lines:
    """sys.setprofile function: the calls made for an ingredient line, from a named place (ENTRIES) until it returns."""
    SHOWN, LARGE = 1000, 200                                       # characters shown of a value; entries of a value that is only counted

    def __init__(self, recorder, root, entries, calls=None, kinds=None):
        self.rec, self.root, self.entries = recorder, root.rstrip(os.sep) + os.sep, entries
        self.examples = {plain_text(x): x for x in calls or ()}
        self.kinds = kinds                                         # {line: its kinds}, or None without --coverage
        self.stacks, self.codes, self.n = {}, {}, 0
        self.seen, self.reached, self.unfollowed = set(), set(), set()

    def about(self, code):
        """(file, named place or None) of a function; the file is "" outside this repository."""
        name = code.co_filename
        f = os.path.abspath(name)                                  # "<frozen importlib._bootstrap>" is not a file of any folder
        ours = f.startswith(self.root) and name != OWN and f"{os.sep}venv{os.sep}" not in f and not name.startswith("<") and not code.co_name.startswith("<")
        file = f[len(self.root):] if ours else ""
        self.codes[code] = got = (file, self.entries.get((file, code.co_name)))
        return got

    def show(self, v):
        if isinstance(v, (dict, list, tuple, set, frozenset)) and len(v) > self.LARGE:
            return f"<{type(v).__name__} of {len(v)} entries>"
        try:
            t = self.rec.json.dumps(v, ensure_ascii=False, default=lambda x: f"<{type(x).__name__}>")
        except (TypeError, ValueError, RecursionError):
            t = f"<{type(v).__name__}>"
        return t if len(t) <= self.SHOWN else t[:self.SHOWN] + "..."

    def fact(self, line, file, code):
        """--coverage: a line, and a kind of line in a function, each written the first time only."""
        if line not in self.seen:
            self.seen.add(line)
            self.rec.write({"ev": "seen", "line": line})
        kinds = self.kinds.get(line, NOT_LISTED)
        if (code, kinds) not in self.reached:
            self.reached.add((code, kinds))
            for kind in kinds:
                if (code, kind) not in self.reached:
                    self.reached.add((code, kind))
                    self.rec.write({"ev": "reached", "kind": kind, "file": file, "function": code.co_name, "line": line})

    def __call__(self, frame, event, arg):
        if event != "call" and event != "return":
            return
        code = frame.f_code
        file, entry = self.codes.get(code) or self.about(code)
        if not file:
            return
        me = self.rec.ident()
        if me in self.rec.busy:
            return
        self.rec.busy.add(me)
        try:
            stack = self.stacks.setdefault(me, [])
            if event == "return":
                if stack and stack[-1][0] is frame:
                    _, _, number, names, before = stack.pop()
                    if number:
                        values = frame.f_locals
                        after = {k: s for k in names if k in values for s in [self.show(values[k])] if s != before[k] and type(values[k]) in (dict, list)}
                        self.rec.write({"ev": "return", "call": number, "value": self.show(arg), "changed": after})
                return
            line, starts = (stack[-1][1], False) if stack else (None, True)
            if not stack and entry:
                v = frame.f_locals.get(entry[0])
                if entry[1] and isinstance(v, dict):
                    v = v.get(entry[1])
                line = plain_text(v) if isinstance(v, str) else None
            if not line:
                if code not in self.unfollowed:
                    self.unfollowed.add(code)
                    self.rec.write({"ev": "no line", "file": file, "function": code.co_name})
                return
            if self.kinds is not None:
                self.fact(line, file, code)
            number, names, shown = None, (), {}
            if line in self.examples:
                self.n += 1
                number, values = self.n, frame.f_locals
                count = code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)
                names = code.co_varnames[:count]
                shown = {k: self.show(values[k]) for k in names if k in values}
                self.rec.write({"ev": "call", "call": number, "inside": None if starts else stack[-1][2], "file": file, "function": code.co_name,
                                "first line": code.co_firstlineno, "lines": {self.examples[line]: "line"} if starts else {}, "arguments": shown})
            stack.append((frame, line, number, names, shown))
        except Exception as e:
            self.rec.write({"ev": "trace error", "path": f"{file} {code.co_name}", "how": repr(e)[:200]})
        finally:
            self.rec.busy.discard(me)


def read_lines(path, plain=False):
    """{line: its kinds} of a CSV with a column "line" and, for the coverage list, a column "cases". plain: one space between words."""
    import csv
    out, same = {}, {}
    with open(path, newline="", encoding="utf-8") as fh:
        rows = csv.reader(fh)
        head = next(rows)
        at, cases = head.index("line"), head.index("cases") if "cases" in head else None
        for i, r in enumerate(rows, 1):
            if r and r[at].strip():
                kinds = r[cases] if cases is not None else ""
                if kinds not in same:
                    same[kinds] = tuple(x for x in kinds.split("; ") if x) or NO_CASE
                out[plain_text(r[at]) if plain else r[at]] = same[kinds]
            if i % 1000000 == 0:
                print(f"line list read: {i}", flush=True)
    print(f"line list read: {len(out)} lines of {os.path.basename(path)}", flush=True)
    return out


def install(folder, calls=None, program="", role="main", root=ROOT, coverage=None, entries=None):
    """Start recording in this process and in every pool worker it starts."""
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    import multiprocessing.spawn as spawn
    rec = Recorder(folder, calls, program, role)
    how = "calls" if calls and not coverage else "coverage" if coverage and not calls else "calls and coverage" if calls else "files"
    rec.write({"ev": "trace started", "path": folder, "how": how})
    plain = spawn.get_command_line
    head = ("import importlib.util as u; s = u.spec_from_file_location('run_traced', %r); m = u.module_from_spec(s); "
            "s.loader.exec_module(m); m.install(%r, %r, %r, 'pool worker', %r, %r, %r); " % (HERE, folder, calls, program, root, coverage, entries))

    def get_command_line(**kw):
        cmd = plain(**kw)
        if "-c" in cmd:
            i = cmd.index("-c") + 1
            cmd = [*cmd[:i], head + cmd[i], *cmd[i + 1:]]
        return cmd
    spawn.get_command_line = get_command_line
    follow = None
    if calls or coverage:
        kinds = read_lines(coverage, plain=True) if coverage else None
        follow = Lines(rec, root, ENTRIES if entries is None else entries, read_lines(calls) if calls else None, kinds)
    sys.addaudithook(rec.hook)
    if follow:
        import threading
        threading.setprofile(follow)
        sys.setprofile(follow)


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    folder, rest, calls, coverage = os.path.abspath(argv[0]), argv[1:], None, None
    while rest and rest[0] in ("--calls", "--coverage"):
        if rest[0] == "--calls":
            calls, rest = os.path.abspath(rest[1]), rest[2:]
        else:
            coverage, rest = os.path.abspath(rest[1]), rest[2:]
    if rest and rest[0] == "-I":
        rest = rest[1:]
        if not sys.flags.isolated:
            extra = (["--calls", calls] if calls else []) + (["--coverage", coverage] if coverage else [])
            os.execv(sys.executable, [sys.executable, "-I", HERE, folder, *extra, *rest])
    module = rest[:1] == ["-m"]
    rest = rest[1:] if module else rest
    if not rest:
        sys.exit(__doc__)
    if not sys.flags.isolated and not getattr(sys.flags, "safe_path", False):
        sys.path[0] = os.getcwd() if module else os.path.dirname(os.path.realpath(rest[0]))
    import runpy
    target = rest[0]
    sys.argv = list(rest)
    install(folder, calls, ("-m " if module else "") + target, coverage=coverage)
    if module:
        runpy.run_module(target, run_name="__main__", alter_sys=True)
    else:
        runpy.run_path(os.path.abspath(target), run_name="__main__")


if __name__ == "__main__":
    main(sys.argv[1:])
