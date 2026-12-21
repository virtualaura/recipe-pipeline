"""06-DEC PO batch (fetch/challenge_sites.py): a browser lost mid-pass ended a run without a time budget
with a TypeError, and a JavaScript dialog took the Playwright driver down.

No browser and no network: the message helper is a pure function, and the dialog handler is called
with fake page and dialog objects."""
from __future__ import annotations

import asyncio

from crawl.a6_fetch import pass_stop_reason
from crawl.fetch import guard_dialogs


def test_stop_reason_browser_gone_without_budget():
    # challenge_sites passes budget_s=None; this was the TypeError.
    assert pass_stop_reason(None, True) == "browser closed"


def test_stop_reason_browser_gone_with_budget():
    assert pass_stop_reason(3600.0, True) == "browser closed"


def test_stop_reason_budget_reached():
    assert pass_stop_reason(3600.0, False) == "pass budget 3600 s reached"


def test_stop_reason_never_raises():
    assert isinstance(pass_stop_reason(None, False), str)


class FakeDialog:
    def __init__(self, kind: str, fail: bool = False):
        self.type = kind
        self.fail = fail
        self.calls: list[str] = []

    async def _answer(self, name: str) -> None:
        self.calls.append(name)
        if self.fail:
            raise RuntimeError("Page.handleJavaScriptDialog: No dialog is showing")

    async def accept(self) -> None:
        await self._answer("accept")

    async def dismiss(self) -> None:
        await self._answer("dismiss")


class FakePage:
    def __init__(self):
        self.handlers: dict = {}

    def on(self, name, handler) -> None:
        self.handlers[name] = handler


def _answer(dialog: FakeDialog) -> FakeDialog:
    page = FakePage()
    guard_dialogs(page)
    assert "dialog" in page.handlers
    asyncio.run(page.handlers["dialog"](dialog))
    return dialog


def test_alert_is_dismissed():
    assert _answer(FakeDialog("alert")).calls == ["dismiss"]


def test_confirm_and_prompt_are_dismissed():
    assert _answer(FakeDialog("confirm")).calls == ["dismiss"]
    assert _answer(FakeDialog("prompt")).calls == ["dismiss"]


def test_beforeunload_is_accepted_so_the_page_can_leave():
    assert _answer(FakeDialog("beforeunload")).calls == ["accept"]


def test_a_dialog_that_is_already_gone_does_not_raise():
    # The driver's own error text from the 06-DEC run.
    assert _answer(FakeDialog("alert", fail=True)).calls == ["dismiss"]
    assert _answer(FakeDialog("beforeunload", fail=True)).calls == ["accept"]
