"""Live check of the installed-Chrome loader. Skipped unless `--run-network`; loads one public page, writes nothing."""
import asyncio

import pytest

from crawl.recipe_gate import is_recipe_html
from pipeline.browser import HeadlessChrome

URL = "https://cookieandkate.com/"   # a bot-check site that headless Chrome opened in the 05-DEC test


@pytest.mark.network
def test_headless_chrome_loads_a_page():
    async def go():
        async with HeadlessChrome(size=1) as pool:
            return await pool.render(URL)
    res = asyncio.run(go())
    # reports/phase4/throttled-sites-probe-05DEC2026.csv: plain 403 "Just a moment...", headless Chrome 200
    assert res.outcome == "ok", res.error
    assert res.tier == "headless"
    assert res.html and "just a moment" not in res.html[:2000].lower()
    print("is_recipe_html:", is_recipe_html(res.html, res.final_url))
