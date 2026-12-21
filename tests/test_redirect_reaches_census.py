"""A redirected address is not uploaded. The address the page names is."""
import gzip
from pathlib import Path

from common import db
from crawl.a7_upload import Uploader, crc32c_b64
from crawl.canonicalize import canonicalize, url_hash


class _Store:
    def __init__(self):
        self.store = {}

    def upload(self, name, data, content_type):
        self.store[name] = data

    def remote_crc32c(self, name):
        return crc32c_b64(self.store[name])


def test_the_landed_address_is_what_upload_and_census_would_keep(tmp_path: Path):
    conn = db.init_crawl(tmp_path / "crawl.db")
    staging = tmp_path / "staging"
    asked = canonicalize("https://www.bonappetit.com/recipe/epi-syn-pie")
    landed = canonicalize("https://www.epicurious.com/recipes/food/views/pie")
    asked_hash = url_hash(asked)
    landed_hash = url_hash(landed)
    db.insert_url_if_new(conn, asked_hash, "bonappetit.com", asked, asked, "sitemap")
    db.insert_url_if_new(conn, landed_hash, "epicurious.com", landed, landed, "sitemap")
    conn.execute(
        "UPDATE urls SET status='skipped', last_error='redirected' WHERE url_hash=?",
        (asked_hash,),
    )
    conn.execute(
        "UPDATE urls SET status='fetched', fetched_at=? WHERE url_hash=?",
        (db.utcnow(), landed_hash),
    )
    conn.commit()
    folder = staging / "epicurious.com"
    folder.mkdir(parents=True)
    (folder / f"{landed_hash}.html.gz").write_bytes(gzip.compress(b"<html>pie</html>"))

    up = Uploader(conn, staging, _Store(), raw_prefix="new",
                  snapshot_prefix="state-snapshots", cap_gb=20, batch_files=10)
    assert up.drain() == {"uploaded": 1, "failed": 0}

    old = conn.execute("SELECT status, gcs_html FROM urls WHERE url_hash=?", (asked_hash,)).fetchone()
    new = conn.execute("SELECT status, url, gcs_html FROM urls WHERE url_hash=?", (landed_hash,)).fetchone()
    assert old["status"] == "skipped"
    assert old["gcs_html"] is None
    assert new["status"] == "uploaded"
    assert new["url"] == landed
    assert new["gcs_html"] == f"new/epicurious.com/{landed_hash}.html.gz"
    assert set(up.backend.store) == {new["gcs_html"]}

    # Same filter markup_census --add-new uses. It stores urls.url.
    census = conn.execute(
        "SELECT url, gcs_html FROM urls WHERE status='uploaded' AND gcs_html LIKE 'new/%'"
    ).fetchall()
    assert [tuple(r) for r in census] == [(landed, new["gcs_html"])]
