"""Split the Supabase lookup into overwrite and delete lists."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_write_overwrite_and_delete_lists():
    raw = (ROOT / "reports/phase4/supabase-address-count.txt").read_text().split("---DELETE---")
    change = {u.strip() for u in raw[0].splitlines() if u.startswith("http")}
    delete = {u.strip() for u in raw[1].split("---COUNTS---")[0].splitlines() if u.startswith("http")}
    pairs = list(csv.DictReader((ROOT / "reports/phase4/old-address-to-real-address.csv").open()))
    by_old = {r["old_address"]: r["real_address"] for r in pairs}
    out_dir = ROOT / "reports/phase4"
    for name, keys in (("overwrite-url.csv", change), ("delete-old-url.csv", delete)):
        with (out_dir / name).open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["old_address", "real_address"])
            for old in sorted(keys):
                w.writerow([old, by_old[old]])
    assert len(change) == 169
    assert len(delete) == 91
