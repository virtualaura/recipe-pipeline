"""Loaded by every Python process when TRACE_FILES names a folder: notes each path below this repository, or below the old ones,
that is opened, connected to, or only tested for existence while it does not exist (a silent skip leaves no other mark)."""
import atexit, os, sys

OUT = os.environ.get("TRACE_FILES")
if OUT:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    HOME = os.path.dirname(ROOT)
    missing, real_stat, out_fd = set(), os.stat, None

    def note(p):
        global out_fd
        if not isinstance(p, (str, os.PathLike)):
            return
        p = os.fspath(p)
        if isinstance(p, bytes) or "/venv/" in p or "__pycache__" in p:
            return
        p = os.path.abspath(p.replace("file:", "").split("?")[0])
        if not p.startswith(HOME) or p in missing or p.startswith(OUT):
            return
        outside = not p.startswith(ROOT + "/") and p != ROOT and p != HOME
        try:
            real_stat(p)
            if not outside:
                return
        except OSError:
            pass
        missing.add(p)
        if out_fd is None or out_fd[0] != os.getpid():
            out_fd = (os.getpid(), os.open(f"{OUT}/{os.getpid()}.txt", os.O_CREAT | os.O_APPEND | os.O_WRONLY))
        os.write(out_fd[1], (p + "\n").encode())

    class Stat:                                  # an object, not a function: pathlib of Python 3.9 stores os.stat on a class
        def __call__(self, p, *a, **k):
            note(p)
            return real_stat(p, *a, **k)

    os.stat = Stat()
    busy = []

    def hook(ev, args):
        if ev in ("open", "sqlite3.connect", "os.listdir", "os.scandir") and args and not busy:
            busy.append(1)
            try:
                note(args[0])
            finally:
                busy.pop()
    sys.addaudithook(hook)
