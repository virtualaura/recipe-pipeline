"""Per-domain politeness scheduler (SSOT § D.4).

One token bucket per domain, burst 1: at most one request per crawl_delay
seconds. Delays adapt to server behavior:
  429/503        → delay ×2, capped at max_crawl_delay_s
  50 consecutive OK → delay ×0.75, floored at the domain's floor
The floor is min_crawl_delay_s, raised per domain by a declared robots.txt
crawl-delay.

The scheduler never sleeps — it answers "may domain X fetch now?" and "how
long until it may?". Callers (the async fetch loop) do the waiting. The
clock is injectable so tests run on simulated time.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class _DomainState:
    delay: float
    floor: float
    next_allowed_at: float = 0.0
    consecutive_ok: int = 0


@dataclass
class PolitenessScheduler:
    default_delay: float = 1.0
    max_delay: float = 30.0
    min_delay: float = 1.0
    speedup_after_ok: int = 50
    clock: Callable[[], float] = time.monotonic
    _domains: dict[str, _DomainState] = field(default_factory=dict)

    def _state(self, domain: str) -> _DomainState:
        if domain not in self._domains:
            self._domains[domain] = _DomainState(
                delay=self.default_delay, floor=self.min_delay
            )
        return self._domains[domain]

    def set_robots_delay(self, domain: str, seconds: float) -> None:
        """Raise the domain's floor to a robots.txt-declared crawl-delay."""
        state = self._state(domain)
        state.floor = max(self.min_delay, seconds)
        state.delay = max(state.delay, state.floor)

    def wait_time(self, domain: str) -> float:
        """Seconds until the domain's next request is allowed (0 = now)."""
        return max(0.0, self._state(domain).next_allowed_at - self.clock())

    def try_acquire(self, domain: str) -> bool:
        """Reserve the domain's next request slot. False = not yet allowed."""
        state = self._state(domain)
        now = self.clock()
        if now < state.next_allowed_at:
            return False
        state.next_allowed_at = now + state.delay
        return True

    def record_response(self, domain: str, outcome: str,
                        retry_after: float | None = None) -> None:
        """outcome: 'ok' | 'throttled' (429/503) | 'error' (anything else).

        `retry_after` is the server's own answer to "when may I come back"
        (Def-31). When present it sets the next allowed time directly, instead of
        the blind doubling — waiting longer than asked wastes capacity, waiting
        less earns another 429.
        """
        state = self._state(domain)
        if retry_after is not None:
            state.next_allowed_at = max(state.next_allowed_at,
                                        self.clock() + min(retry_after, self.max_delay))
        if outcome == "ok":
            state.consecutive_ok += 1
            if state.consecutive_ok >= self.speedup_after_ok:
                state.delay = max(state.floor, state.delay * 0.75)
                state.consecutive_ok = 0
        elif outcome == "throttled":
            state.delay = min(self.max_delay, state.delay * 2)
            state.consecutive_ok = 0
        elif outcome == "error":
            state.consecutive_ok = 0
        else:
            raise ValueError(f"invalid outcome: {outcome}")

    def current_delay(self, domain: str) -> float:
        return self._state(domain).delay
