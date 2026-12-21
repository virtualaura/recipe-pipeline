"""Run one SQL file on Supabase through the connection of the push (`phase5.push_supabase.connection`). Run by the PO.

The file runs in one psql session and stops at the first error. Results of its selects are printed. The connection
string and the password are not printed.

    venv/bin/python -m phase5.run_sql phase5/sql/05-line-counts-v2.sql
"""
import argparse
import subprocess
import sys
from pathlib import Path

from phase5.push_supabase import connection


def main(path, url_env="SUPABASE_DB_URL"):
    """psql's exit code; 0 only when every statement of the file passed."""
    if not Path(path).is_file():
        sys.exit(f"no such file: {path}")
    url, env = connection(url_env)
    r = subprocess.run(["psql", "-X", "-v", "ON_ERROR_STOP=1", url, "-f", str(path)],
                       capture_output=True, text=True, env=env)
    print(r.stdout.replace(url, "<url>"), end="")
    print(r.stderr.replace(url, "<url>"), end="", file=sys.stderr)
    print("done" if r.returncode == 0 else f"FAILED (psql exit {r.returncode})")
    return r.returncode


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("file")
    a.add_argument("--url-env", default="SUPABASE_DB_URL")
    x = a.parse_args()
    sys.exit(main(x.file, x.url_env))
