"""URL canonicalization + skip rules (SSOT § D.3).

canonicalize() maps every alias of a page to one canonical string — the
dedup key for the frontier (url_hash = sha1(canonical)). skip() returns a
reason string for URLs that must not enter the frontier (infinite URL
spaces: tags, print views, feeds, deep pagination), or None to keep.

Path case is preserved (paths are case-sensitive); scheme is preserved
(http and https may serve different content — merging them is a per-domain
call, not a global one).
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit

# Query parameters are an ALLOW-LIST, not a blocklist (Def-27). Blocklisting failed:
# the live frontier carried 36,008 distinct parameter names — CMS form fields,
# pagination offsets, SERP tracking, and injected payloads — and junk mints a fresh
# name almost every time. Reviewed against all 36,008 (`reports/query-params-review.csv`),
# nothing was worth keeping except old-style WordPress numeric permalinks, which do
# address a distinct page. Everything else is dropped, which subsumes the former
# tracking-parameter and UI-toggle strips.
_QUERY_KEEP = {"p", "page_id"}       # kept only when the value is all digits

_PAGINATION_CAP = 10  # /page/N beyond this is listing noise, not content

# Two classes of skip rule (§ D.3).
# (a) Infinite URL spaces — a crawl can walk these forever.
# (b) Content-type exclusion (Def-20) — pages that cannot hold recipe HTML. A
#     recipe VIDEO is not a recipe. Every class-(b) pattern is anchored with
#     (/|$) so localized recipe vocabulary is not caught as a substring:
#     a bare /tv would swallow /tvorog (Russian cheese, on bread.su).
_SKIP_RULES: list[tuple[str, re.Pattern[str]]] = [
    # (a) infinite URL spaces
    ("tag_page", re.compile(r"/tag/", re.I)),
    ("print_view", re.compile(r"/print(/|$)", re.I)),
    ("feed", re.compile(r"/feed(/|$)", re.I)),
    ("wp_json", re.compile(r"/wp-json(/|$)", re.I)),
    ("amp_variant", re.compile(r"/amp/?$", re.I)),
    ("search_page", re.compile(r"/search(/|$)", re.I)),
    ("author_page", re.compile(r"/author/", re.I)),
    # (b) content-type exclusion — no recipe HTML lives here
    ("media_video", re.compile(r"/videos?(/|$)", re.I)),
    ("media_watch", re.compile(r"/watch(/|$)", re.I)),
    ("media_episode", re.compile(r"/episodes?(/|$)", re.I)),
    ("media_podcast", re.compile(r"/podcasts?(/|$)", re.I)),
    ("media_player", re.compile(r"/player(/|$)", re.I)),
    ("media_webinar", re.compile(r"/webinars?(/|$)", re.I)),
    ("media_gallery", re.compile(r"/(photos?|gallery|galleries|slideshows?)(/|$)", re.I)),
    ("media_tv", re.compile(r"/tv(/|$)", re.I)),
    # (b2) Binary / archive downloads — never recipe HTML. Path must END with the
    # extension (optional querystring already stripped by canonicalize). Caught
    # live 28-JUL: osuosl.org FTP mirror served a 4 GB .iso into sync gzip and
    # stalled the event loop.
    ("binary_file", re.compile(
        r"\.(?:"
        r"tar\.gz|tar\.bz2|tar\.xz|tgz|"
        r"iso|img|dmg|exe|msi|apk|deb|rpm|pkg|"
        r"zip|7z|rar|tar|gz|bz2|xz|"
        r"pdf|epub|mobi|"
        r"mp4|mkv|avi|mov|wmv|webm|mp3|flac|wav|ogg|"
        r"sqlite|db|dump|vmdk|qcow2"
        r")$",
        re.I,
    )),
    # (c) CMS internals — plugin and system routes, never recipe content. Set by
    # PO 25-JUL after importfood.com yielded 130,952 `/plugins/system/bfnetwork/`
    # URLs. Bounded by slashes, so `/plugins-guide` and `/systems-of-flavor` are
    # unaffected.
    ("cms_plugins", re.compile(r"/plugins/", re.I)),
    ("cms_system", re.compile(r"/system/", re.I)),
    # (d) Not-a-URL (Def-27). Characters that a real site percent-encodes inside a
    # slug, so a raw occurrence means the string was never a page address. These are
    # load-bearing in injection payloads harvested from a vulnerable host's own links
    # (`||DBMS_PIPE.RECEIVE_MESSAGE`, `print(md5(31337))`, `OR 5*5=25`). Chosen from a
    # per-character count over all 833,351 frontier URLs: each of these had ZERO
    # legitimate use. Deliberately EXCLUDED — apostrophe, double quote, dollar, comma
    # and space, which occur in real recipe slugs (`caramel-s'mores-slice`,
    # `courgette,-pesto`, `$46m`, `fried lamb chops`).
    ("junk_chars", re.compile(r"[`|<>{}\[\]^\\*;]")),
    ("junk_embedded_url", re.compile(r"https?:", re.I)),
    ("junk_eq_in_path", re.compile(r"=")),
]

# Round brackets alone are not a marker — `donut-(doughnut)`, `(yemisir-wot)` and
# `(Methi)` are real recipes. A bracket containing a DIGIT is: 15,143 importfood
# payload URLs against zero legitimate ones. Percent-escapes are removed first, so
# `(Lemon%20Rice)` is not read as containing the digits of `%20` (PO 25-JUL).
_PCT_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")
_DIGIT_BRACKETS = re.compile(r"\([^)]*\d[^)]*\)")
_SKIP_QUERY_KEYS = {"print", "replytocom"}
_PAGE_N = re.compile(r"/page/(\d+)(/|$)", re.I)


def decode_entities(url: str) -> str:
    """Undo HTML entity escaping in a URL taken from page source (Def-26).

    An href is HTML, so `?a=1&b=2` ships as `?a=1&amp;b=2`. Without this, every
    parameter after the first arrived named `amp;<name>` — 27,043 live frontier
    URLs carried a literal `&amp;`, and `amp;show_recipes` was the single
    commonest parameter name, which defeated every strip rule downstream.

    Deliberately NOT `html.unescape`: that also expands HTML5 named entities
    written without a semicolon, so `?a=1&times=2` would become `?a=1×=2`. Only
    the escapes actually observed are undone — `&amp;` (repeatedly, for
    `&amp;amp;`), numeric character references, and the quote entities.
    """
    prev = None
    while prev != url:
        prev, url = url, url.replace("&amp;", "&")
    url = url.replace("&quot;", '"').replace("&apos;", "'")
    return re.sub(r"&#(\d{1,5});", lambda m: chr(int(m.group(1))), url)


def canonicalize(url: str) -> str:
    """Normalize a URL to its canonical form. Raises ValueError on URLs
    without scheme+host."""
    parts = urlsplit(decode_entities(url.strip()))
    if not parts.scheme or not parts.netloc:
        raise ValueError(f"not an absolute URL: {url!r}")

    scheme = parts.scheme.lower()
    host = parts.hostname.lower() if parts.hostname else ""
    port = parts.port
    if port and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        host = f"{host}:{port}"

    path = re.sub(r"/{2,}", "/", parts.path) or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    kept = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() in _QUERY_KEEP and v.isdigit()
    ]
    query = urlencode(sorted(kept))

    return urlunsplit((scheme, host, path, query, ""))  # fragment always dropped


def url_hash(canonical_url: str) -> str:
    """Frontier key (SSOT § D.1): sha1 hex of the canonical URL."""
    return hashlib.sha1(canonical_url.encode()).hexdigest()


def skip(
    canonical_url: str,
    extra_patterns: list[re.Pattern[str]] | None = None,
) -> str | None:
    """Return a reason string if the URL must not enter the frontier, else
    None. extra_patterns: per-domain additions (SSOT § D.3), supplied by the
    caller from `config.yaml → domain_rules` (Def-21). Not `domains.notes` —
    that column already carries budget/ceiling messages."""
    parts = urlsplit(canonical_url)
    path = parts.path

    for reason, pattern in _SKIP_RULES:
        if pattern.search(path):
            return reason

    # A payload can also arrive percent-encoded (1,666 live paths carry %7C, %27,
    # %28 or %60), so the not-a-URL classes are tested on the decoded path as well.
    # Safe because the junk set excludes exactly what legitimate escapes decode to —
    # apostrophe, quote, dollar, comma, space.
    decoded = unquote(path)
    if decoded != path:
        for reason, pattern in _SKIP_RULES:
            if reason.startswith("junk_") and pattern.search(decoded):
                return reason

    if _DIGIT_BRACKETS.search(_PCT_ESCAPE.sub("", path)):
        return "junk_digit_brackets"

    for key, _ in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() in _SKIP_QUERY_KEYS:
            return f"query_{key.lower()}"

    m = _PAGE_N.search(path)
    if m and int(m.group(1)) > _PAGINATION_CAP:
        return "deep_pagination"

    for pattern in extra_patterns or []:
        if pattern.search(canonical_url):
            return f"domain_rule:{pattern.pattern}"

    return None
