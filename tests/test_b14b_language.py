"""B14b — language resolution with recorded provenance.

The three cases are real, from the 18-JUL pilot review against the language
tiers (`reports/pilot-candidates-tier-review.md`). Before B14b, `language` was
`langs[0]` — the <html lang> attribute whenever present — so each failed
silently, and language tier is a primary crawl filter (§ C.6)."""

import sqlite3
import tempfile

from common.db import init_discovery, upsert_candidate, write_evidence
from discovery.a4_qualify import (
    is_geo_redirect,
    locale_segments,
    resolve_language,
)


# --- the three real failures -------------------------------------------------

def test_chefkoch_ccTLD_beats_a_wrong_cms_declaration():
    """chefkoch.de is a German portal that declared lang='en'. The ccTLD is
    unambiguous evidence; the declaration is a CMS default."""
    lang, source, flags = resolve_language("chefkoch.de", "en", ["de"])
    assert lang == "de"
    assert source == "tld"
    assert "tld_detection_disagree" in flags


def test_weber_geo_redirect_does_not_become_the_sites_language():
    """weber.com: US/English domain, geo-redirects to /CH/de/home/ from a Swiss
    IP. The German page describes the redirect target, not the site. With a
    gTLD there is no independent evidence, so the value is flagged rather than
    asserted — ranking withholds auto-tiering instead of filing it under 'de'."""
    lang, source, flags = resolve_language(
        "weber.com", "de", ["de"],
        requested_url="https://weber.com/",
        final_url="https://www.weber.com/CH/de/home/",
    )
    assert source == "geo_suspect"
    assert "geo_redirect" in flags
    assert lang == "de"          # what was observed, retained and marked — not discarded


def test_supertoinette_no_signal_is_recorded_as_such():
    """No <html lang>, no usable body text, gTLD. Previously a bare NULL that
    looked identical to 'not yet qualified'."""
    lang, source, flags = resolve_language("supertoinette.com", None, [])
    assert lang is None
    assert source == "none"
    assert flags == ["no_signal"]


# --- the rules the three cases rest on ---------------------------------------

def test_agreement_is_the_strong_case():
    lang, source, flags = resolve_language("giallozafferano.it", "it", ["it"])
    assert (lang, source) == ("it", "tld") and flags == []


def test_body_text_beats_a_contradicting_declaration_on_a_gTLD():
    """No ccTLD to appeal to: prose in the wrong language is rarer than a wrong
    CMS default, so content wins."""
    lang, source, flags = resolve_language("recetasgratis.net", "en", ["es"])
    assert (lang, source) == ("es", "body_over_html")
    assert "html_body_disagree" in flags


def test_multilingual_cctlds_are_not_mapped():
    """swissmilk.ch is German, but .ch is de/fr/it — the TLD cannot decide it,
    so detection must stand."""
    lang, source, _ = resolve_language("swissmilk.ch", "de", ["de"])
    assert (lang, source) == ("de", "agreement")


def test_cctld_fills_a_domain_with_no_content_signal():
    lang, source, flags = resolve_language("kuechengoetter.de", None, [])
    assert (lang, source) == ("de", "tld")
    assert flags == ["no_content_signal"]


def test_declaration_alone_and_body_alone_are_distinguishable():
    assert resolve_language("jow.fr", "fr", [])[1] == "tld"
    assert resolve_language("mrcook.app", "en", [])[1] == "html_lang"
    assert resolve_language("mrcook.app", None, ["en"])[1] == "body_text"


# --- geo-redirect detection --------------------------------------------------

def test_locale_segments_finds_language_and_country_markers():
    assert locale_segments("/CH/de/home/") == {"ch", "de"}
    assert locale_segments("/de-DE/rezepte/") == {"de-de"}
    assert locale_segments("/recipes/apple-pie/") == set()


def test_plain_redirect_without_a_locale_marker_is_not_geo():
    """http→https and www-normalisation must not be mistaken for geo-routing."""
    assert not is_geo_redirect("https://example.com/", "https://www.example.com/")
    assert not is_geo_redirect("https://example.com/", "https://example.com/home/")


def test_locale_already_requested_is_not_a_geo_redirect():
    assert not is_geo_redirect(
        "https://weber.com/CH/de/home/", "https://www.weber.com/CH/de/home/"
    )


def test_no_final_url_is_not_a_geo_redirect():
    assert not is_geo_redirect("https://example.com/", None)


# --- persistence -------------------------------------------------------------

def test_language_source_round_trips_and_migrates():
    with tempfile.TemporaryDirectory() as d:
        path = f"{d}/discovery.db"
        old = sqlite3.connect(path)
        old.executescript(
            "CREATE TABLE candidates (domain TEXT PRIMARY KEY, discovered_via TEXT,"
            " observed_urls TEXT, first_seen_at TEXT NOT NULL);"
            "CREATE TABLE evidence (domain TEXT PRIMARY KEY, language TEXT,"
            " qualified_at TEXT);"
        )
        old.commit()
        old.close()

        conn = init_discovery(path)          # additive migration, as B5.7 / final_url
        assert "language_source" in {r[1] for r in conn.execute(
            "PRAGMA table_info(evidence)")}
        upsert_candidate(conn, "chefkoch.de", via="cc")
        write_evidence(conn, "chefkoch.de", language="de", language_source="tld")
        row = conn.execute(
            "SELECT language, language_source FROM evidence WHERE domain=?",
            ("chefkoch.de",),
        ).fetchone()
        assert (row["language"], row["language_source"]) == ("de", "tld")
