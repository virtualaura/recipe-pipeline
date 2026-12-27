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
- --calls records function calls in files of this repository (sys.setprofile). A call is recorded when an argument holds the text of
  a line of LINES.csv (column "line"), also inside a dict or list, and so is every call made inside it, because those often get
  text that is already cleaned.
- --coverage records a compact row (line, file, function) when a call holds a line of that CSV. It looks the text up in an index
  of those lines; it does not scan every coverage line for every text. A short line still has to be the whole text. Nested calls
  are recorded for the same line. --calls and --coverage may be given together.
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


class Calls:
    """sys.setprofile function: calls that hold a chosen line, and every call inside them."""
    MAX_NODES, MAX_TEXT, SHOWN, MIN_PART = 5000, 5000, 1000, 12

    def __init__(self, recorder, lines, root):
        self.rec, self.root = recorder, root.rstrip(os.sep) + os.sep
        self.lines = {" ".join(x.split()): x for x in lines}
        self.parts = [x for x in self.lines if len(x) >= self.MIN_PART]    # a short line ("salt") must be the whole text
        self.stacks, self.ours, self.n, self.cut = {}, {}, 0, set()

    def holds(self, value):
        """({line: "line" or "list"}, cut short). "list": the line is one of several texts, inside a list."""
        out, todo, nodes = {}, [(value, "line")], 0
        while todo:
            v, where = todo.pop()
            nodes += 1
            if nodes > self.MAX_NODES:
                return out, True
            if isinstance(v, str):
                if v and len(v) <= self.MAX_TEXT:
                    t = " ".join(v.split())
                    if t in self.lines:
                        found = [t]
                    else:
                        found = [x for x in self.parts if x in t]
                    for x in found:
                        if out.get(x) != "line":
                            out[x] = where
            elif type(v) is dict:
                todo.extend((x, where) for x in v.values())
                todo.extend((x, "list") for x in v if type(x) in (str, tuple))
            elif type(v) in (list, tuple, set, frozenset):
                below = where if len(v) == 1 or type(v) is tuple else "list"
                todo.extend((x, below) for x in v)
            elif isinstance(v, dict):                          # Counter, defaultdict
                todo.extend((x, "list") for x in dict.values(v))
                todo.extend((x, "list") for x in dict.keys(v) if type(x) in (str, tuple))
        return out, False

    def show(self, v):
        try:
            t = self.rec.json.dumps(v, ensure_ascii=False, default=lambda x: f"<{type(x).__name__}>")
        except (TypeError, ValueError, RecursionError):
            t = f"<{type(v).__name__}>"
        return t if len(t) <= self.SHOWN else t[:self.SHOWN] + "..."

    def __call__(self, frame, event, arg):
        if event not in ("call", "return"):
            return
        code = frame.f_code
        mine = self.ours.get(code)
        if mine is None:
            f = os.path.abspath(code.co_filename)
            mine = f[len(self.root):] if f.startswith(self.root) and code.co_filename != OWN and f"{os.sep}venv{os.sep}" not in f else ""
            self.ours[code] = mine = "" if code.co_name.startswith("<") else mine
        if not mine:
            return
        me = self.rec.ident()
        if me in self.rec.busy:
            return
        self.rec.busy.add(me)
        try:
            stack = self.stacks.setdefault(me, [])
            if event == "return":
                if stack and stack[-1][0] is frame:
                    _, number, names, before = stack.pop()
                    values = frame.f_locals
                    after = {k: s for k in names if k in values for s in [self.show(values[k])] if s != before[k] and type(values[k]) in (dict, list)}
                    self.rec.write({"ev": "return", "call": number, "value": self.show(arg), "changed": after})
                return
            n = code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)
            names, values = code.co_varnames[:n], frame.f_locals
            args = {k: values[k] for k in names if k in values}
            held, cut = {}, False
            for v in args.values():
                found, short = self.holds(v)
                cut = cut or short
                for line, where in found.items():
                    if held.get(line) != "line":
                        held[line] = where
            if cut and (mine, code.co_name) not in self.cut:
                self.cut.add((mine, code.co_name))
                self.rec.write({"ev": "arguments not read to the end", "path": mine, "how": code.co_name})
            if not held and not stack:
                return
            self.n += 1
            shown = {k: self.show(v) for k, v in args.items()}
            self.rec.write({"ev": "call", "call": self.n, "inside": stack[-1][1] if stack else None, "file": mine, "function": code.co_name,
                            "first line": code.co_firstlineno, "lines": {self.lines[x]: w for x, w in held.items()}, "arguments": shown})
            stack.append((frame, self.n, names, shown))
        except Exception as e:
            self.rec.write({"ev": "trace error", "path": f"{mine} {code.co_name}", "how": repr(e)[:200]})
        finally:
            self.rec.busy.discard(me)


class Index:
    """Lookup of coverage lines: exact text, and substring of a long line, without scanning the whole list."""
    MIN_PART = 12

    def __init__(self, lines):
        self.orig = {" ".join(x.split()): x for x in lines}
        self.short = {t for t in self.orig if len(t) < self.MIN_PART}
        long = [t for t in self.orig if len(t) >= self.MIN_PART]
        self.goto, self.fail, self.out = [{}], [0], [[]]
        print(f"coverage index: building {len(long)} long lines", flush=True)
        for i, p in enumerate(long, 1):
            node = 0
            for ch in p:
                nxt = self.goto[node].get(ch)
                if nxt is None:
                    nxt = len(self.goto)
                    self.goto[node][ch] = nxt
                    self.goto.append({})
                    self.fail.append(0)
                    self.out.append([])
                node = nxt
            self.out[node].append(p)
            if i % 100000 == 0 or i == len(long):
                print(f"coverage index: {i}/{len(long)} lines, {len(self.goto)} nodes", flush=True)
        queue = list(self.goto[0].values())
        for n, node in enumerate(queue, 1):
            for ch, nxt in self.goto[node].items():
                queue.append(nxt)
                f = self.fail[node]
                while f and ch not in self.goto[f]:
                    f = self.fail[f]
                self.fail[nxt] = self.goto[f].get(ch, 0)
                if self.fail[nxt] == nxt:
                    self.fail[nxt] = 0
            if n % 100000 == 0 or n == len(queue):
                print(f"coverage index: fail links {n}/{len(queue)}", flush=True)
        print(f"coverage index: ready, {len(self.goto)} nodes", flush=True)

    def find(self, text):
        t = " ".join(text.split())
        if not t:
            return []
        found = []
        if t in self.orig:
            found.append(t)
        if len(t) < self.MIN_PART:
            return found
        node = 0
        for ch in t:
            while node and ch not in self.goto[node]:
                node = self.fail[node]
            node = self.goto[node].get(ch, 0)
            walk = node
            while True:
                for p in self.out[walk]:
                    if p not in found:
                        found.append(p)
                if not walk:
                    break
                walk = self.fail[walk]
        return found


class Coverage:
    """sys.setprofile function: compact rows for coverage lines, and every call inside them."""
    MAX_NODES, MAX_TEXT = 5000, 5000

    def __init__(self, recorder, lines, root):
        self.rec, self.root = recorder, root.rstrip(os.sep) + os.sep
        self.index = Index(lines)
        self.stacks, self.ours = {}, {}

    def holds(self, value):
        out, todo, nodes = set(), [value], 0
        while todo:
            v = todo.pop()
            nodes += 1
            if nodes > self.MAX_NODES:
                return out
            if isinstance(v, str):
                if v and len(v) <= self.MAX_TEXT:
                    out.update(self.index.find(v))
            elif type(v) is dict:
                todo.extend(v.values())
                todo.extend(x for x in v if type(x) in (str, tuple))
            elif type(v) in (list, tuple, set, frozenset):
                todo.extend(v)
            elif isinstance(v, dict):
                todo.extend(dict.values(v))
                todo.extend(x for x in dict.keys(v) if type(x) in (str, tuple))
        return out

    def __call__(self, frame, event, arg):
        if event not in ("call", "return"):
            return
        code = frame.f_code
        mine = self.ours.get(code)
        if mine is None:
            f = os.path.abspath(code.co_filename)
            mine = f[len(self.root):] if f.startswith(self.root) and code.co_filename != OWN and f"{os.sep}venv{os.sep}" not in f else ""
            self.ours[code] = mine = "" if code.co_name.startswith("<") else mine
        if not mine:
            return
        me = self.rec.ident()
        if me in self.rec.busy:
            return
        self.rec.busy.add(me)
        try:
            stack = self.stacks.setdefault(me, [])
            if event == "return":
                if stack and stack[-1][0] is frame:
                    stack.pop()
                return
            n = code.co_argcount + code.co_kwonlyargcount + bool(code.co_flags & 4) + bool(code.co_flags & 8)
            names, values = code.co_varnames[:n], frame.f_locals
            held = set()
            for k in names:
                if k in values:
                    held |= self.holds(values[k])
            if not held and not stack:
                return
            lines = held or stack[-1][1]
            for line in lines:
                self.rec.write({"ev": "coverage", "line": self.index.orig[line], "file": mine, "function": code.co_name})
            stack.append((frame, lines))
        except Exception as e:
            self.rec.write({"ev": "trace error", "path": f"{mine} {code.co_name}", "how": repr(e)[:200]})
        finally:
            self.rec.busy.discard(me)


def read_lines(path):
    import csv
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for i, r in enumerate(csv.DictReader(fh), 1):
            if (r["line"] or "").strip():
                rows.append(r["line"])
            if i % 200000 == 0:
                print(f"coverage lines read: {i}", flush=True)
    print(f"coverage lines read: {len(rows)}", flush=True)
    return rows


def install(folder, calls=None, program="", role="main", root=ROOT, coverage=None):
    """Start recording in this process and in every pool worker it starts."""
    folder = os.path.abspath(folder)
    os.makedirs(folder, exist_ok=True)
    import multiprocessing.spawn as spawn
    rec = Recorder(folder, calls, program, role)
    how = "calls" if calls and not coverage else "coverage" if coverage and not calls else "calls and coverage" if calls else "files"
    rec.write({"ev": "trace started", "path": folder, "how": how})
    plain = spawn.get_command_line
    head = ("import importlib.util as u; s = u.spec_from_file_location('run_traced', %r); m = u.module_from_spec(s); "
            "s.loader.exec_module(m); m.install(%r, %r, %r, 'pool worker', %r, %r); " % (HERE, folder, calls, program, root, coverage))

    def get_command_line(**kw):
        cmd = plain(**kw)
        if "-c" in cmd:
            i = cmd.index("-c") + 1
            cmd = [*cmd[:i], head + cmd[i], *cmd[i + 1:]]
        return cmd
    spawn.get_command_line = get_command_line
    call_prof = Calls(rec, read_lines(calls), root) if calls else None
    cov_prof = Coverage(rec, read_lines(coverage), root) if coverage else None
    sys.addaudithook(rec.hook)
    if call_prof or cov_prof:
        import threading

        def profile(frame, event, arg):
            if call_prof:
                call_prof(frame, event, arg)
            if cov_prof:
                cov_prof(frame, event, arg)
        threading.setprofile(profile)
        sys.setprofile(profile)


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
