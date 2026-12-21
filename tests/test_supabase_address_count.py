"""One read of Supabase for the old-address list. Not part of the regular suite."""
import csv
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_count_old_and_real_addresses_in_supabase():
    if not os.environ.get("SUPABASE_ADDRESS_COUNT"):
        return
    env = os.environ.copy()
    for line in (ROOT / "secrets/catalogue-loop.env").read_text().splitlines():
        if line.startswith("SUPABASE_DB_PASSWORD="):
            env["PGPASSWORD"] = line.split("=", 1)[1].strip().strip("'\"")
    url = (ROOT / "supabase/.temp/pooler-url").read_text().strip()
    rows = list(csv.DictReader((ROOT / "reports/phase4/old-address-to-real-address.csv").open()))
    values = []
    for r in rows:
        old = r["old_address"].replace("'", "''")
        real = r["real_address"].replace("'", "''")
        values.append(f"('{old}', '{real}')")
    sql = f"""
CREATE TEMP TABLE map (old_address text, real_address text);
INSERT INTO map VALUES {", ".join(values)};
CREATE TEMP TABLE hit AS
SELECT m.old_address, m.real_address,
       EXISTS (SELECT 1 FROM public.recipes r WHERE r.url = m.old_address) AS old_exact,
       EXISTS (SELECT 1 FROM public.recipes r WHERE r.url = m.real_address) AS real_exact
FROM map m;
\\copy (SELECT old_address FROM hit WHERE old_exact AND NOT real_exact ORDER BY 1) TO STDOUT WITH CSV
\\echo ---DELETE---
\\copy (SELECT old_address FROM hit WHERE old_exact AND real_exact ORDER BY 1) TO STDOUT WITH CSV
\\echo ---COUNTS---
SELECT 'old_exact', count(*) FROM hit WHERE old_exact
UNION ALL SELECT 'real_exact', count(*) FROM hit WHERE real_exact
UNION ALL SELECT 'change', count(*) FROM hit WHERE old_exact AND NOT real_exact
UNION ALL SELECT 'delete', count(*) FROM hit WHERE old_exact AND real_exact
UNION ALL SELECT 'neither', count(*) FROM hit WHERE NOT old_exact AND NOT real_exact
UNION ALL SELECT 'real_only', count(*) FROM hit WHERE real_exact AND NOT old_exact;
"""
    proc = subprocess.run(
        ["psql", "-X", "-q", "-A", "-F", ",", url],
        input=sql, capture_output=True, text=True, env=env,
    )
    err = proc.stderr.replace(url, "<url>")
    out = ROOT / "reports/phase4/supabase-address-count.txt"
    out.write_text(proc.stdout + ("\n" + err if err else ""))
    assert proc.returncode == 0, err
    print(proc.stdout)
