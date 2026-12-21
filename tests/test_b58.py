"""B5.8 acceptance: numeric-ID recipe leaves, verdict taxonomy
(yes/no/ambiguous/limited_data/blocked), reason routing."""

from discovery.a4_qualify import classify, is_directory_leaf, is_leaf_like, verdict_reason


# --- numeric-ID recipe pages are leaves (nourriture.ru) ------------------------

def test_numeric_id_pages_are_leaves():
    assert is_leaf_like("https://nourriture.ru/recipes/10008") is True
    assert is_leaf_like("https://x.com/recipe/1425.html") is True     # already covered by .html
    assert is_directory_leaf("https://nourriture.ru/recipes/10008", ["/recipes/"]) is True
    # too-short numeric segments stay non-leaf (avoids /p/2, /id/12 pagination-ish)
    assert is_leaf_like("https://x.com/recipes/12") is False
    # a numeric id still must be under a confirmed recipe directory to count as a dir leaf
    assert is_directory_leaf("https://x.com/news/100234", ["/recipes/"]) is False


# --- blocked = no data (B1/B2), distinct from limited_data ---------------------

def test_blocked_when_nothing_discoverable():
    # sampled==0 with no wall → blocked (B2, nothing discoverable)
    assert classify(0, [], 0, sampled=0) == "blocked"
    # explicit access wall → blocked (B1)
    assert classify(0, [], 0, access_blocked=True, sampled=0) == "blocked"


def test_limited_data_when_some_data_but_too_few():
    # found sample URLs but fewer than 3 fetched → limited_data (L1), not blocked
    assert classify(0, [1], 1, sampled=5) == "limited_data"
    assert classify(0, [1, 1], 2, sampled=5) == "limited_data"


def test_blocked_reason_distinguishes_wall_from_no_samples():
    assert "no sample URLs discoverable" in verdict_reason("blocked", 0, [], 0, 0, None, 0)
    assert "access wall" in verdict_reason("blocked", 0, [], 0, 0, "challenge_page", 0)


def test_full_taxonomy_is_five_values():
    seen = {
        classify(1, [0], 3, sampled=3),                                   # yes
        classify(0, [0, 0, 0], 3, sampled=3, on_prefix_fetched=3,         # no
                 non_shell_fetched=3),
        classify(0, [1, 1, 1], 3, sampled=3, on_prefix_fetched=3,         # ambiguous
                 non_shell_fetched=3),
        classify(0, [1], 1, sampled=5),                                   # limited_data
        classify(0, [], 0, sampled=0),                                    # blocked
    }
    assert seen == {"yes", "no", "ambiguous", "limited_data", "blocked"}
