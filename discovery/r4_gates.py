"""R4 rollout gates — enforced, not documented (PO: "add some force to the gates").

A gate that is only written in a plan is decorative: by the time a human reads
the report, two days of bad rows exist. These thresholds are checked while the
batch runs and **halt it**, so a defect or a rate-limit wall costs minutes.

The reference is CAL2 #7 (B5.8, fresh 100 discovered candidates, 18-JUL) — the
last known-good distribution on the real input:

    74 yes · 0 no · 6 ambiguous · 16 limited_data · 4 blocked

Drift from that is the signal. A batch coming back 30% yes or 40% blocked is a
defect, a network problem, or a rate limit — never a discovery about the world.
Evidence rows are written per domain, so a halted run resumes with no loss:
`--from-db` re-selects exactly the domains that have no evidence row yet.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field

# CAL2 #7 (reports/cal2-4.md) — shares of 100 domains.
BASELINE = {
    "yes": 0.74, "no": 0.00, "ambiguous": 0.06,
    "limited_data": 0.16, "blocked": 0.04,
}


@dataclass
class GateThresholds:
    """Abort conditions, fixed BEFORE a run rather than judged during one.

    Bounds are deliberately wide: they catch a broken run, not a merely
    surprising one. A tier-3 batch legitimately looks different from the
    English baseline, so these must not fire on normal variation."""

    min_sample: int = 100         # evaluate rates only once the sample is real
    window: int = 100
    # Rates are judged over the LAST `window` completions, not the whole batch.
    # Cumulative rates punish an early cluster forever: R4.3 hit 28% blocked at
    # 60 domains — volume ordering front-loads large sites, which carry the most
    # bot protection — tripped the 25% gate, and then settled at 12% by domain
    # 250. The halt is sticky, so 2,250 domains were never started over a spike
    # that had already passed. A window ages that out; a real wall sustains.
    max_blocked_rate: float = 0.25        # baseline 0.04 — 6× headroom
    max_limited_data_rate: float = 0.45   # baseline 0.16
    min_yes_rate: float = 0.35            # baseline 0.74 — half is still tolerated
    max_dead_streak: int = 25     # consecutive domains with nothing fetched:
                                  # a network outage or a wall, not site variety
    min_domains_per_minute: float = 5.0
    # Wall-clock throughput, not per-domain latency. Domains run 200-concurrent,
    # so summed per-domain seconds says nothing about how fast a batch finishes:
    # the R4.2 rerun averaged 137 s per domain while completing 54.9 domains per
    # minute, and the old latency gate halted it. Floor is set an order of
    # magnitude below the observed rate — this catches a dying run, not a slow one.


@dataclass
class BatchGate:
    """Running tally with halt authority over the batch."""

    thresholds: GateThresholds = field(default_factory=GateThresholds)
    counts: dict[str, int] = field(default_factory=dict)          # whole batch, for reporting
    recent: deque = field(default_factory=lambda: deque(maxlen=100))  # rolling window
    total: int = 0
    dead_streak: int = 0
    worst_streak: int = 0
    elapsed_s: float = 0.0          # summed per-domain latency, for reporting only
    started_at: float = field(default_factory=time.monotonic)
    halted_reason: str | None = None

    @property
    def halted(self) -> bool:
        return self.halted_reason is not None

    def record(self, verdict: str | None, fetched: int, seconds: float = 0.0) -> None:
        self.total += 1
        self.counts[verdict or "none"] = self.counts.get(verdict or "none", 0) + 1
        if self.recent.maxlen != self.thresholds.window:
            self.recent = deque(self.recent, maxlen=self.thresholds.window)
        self.recent.append(verdict or "none")
        self.elapsed_s += seconds
        if fetched:
            self.dead_streak = 0
        else:
            self.dead_streak += 1
            self.worst_streak = max(self.worst_streak, self.dead_streak)
        if self.halted_reason is None:
            self.halted_reason = self._breach()

    def domains_per_minute(self) -> float | None:
        """Wall-clock completion rate. None until a minute of work has elapsed —
        a rate computed over the first seconds of a batch is noise."""
        minutes = (time.monotonic() - self.started_at) / 60
        if minutes < 1.0:
            return None
        return self.total / minutes

    def rate(self, verdict: str) -> float:
        """Share of this verdict over the whole batch — reporting."""
        return self.counts.get(verdict, 0) / self.total if self.total else 0.0

    def window_rate(self, verdict: str) -> float:
        """Share over the last `window` completions — what the gates judge."""
        if not self.recent:
            return 0.0
        return sum(1 for v in self.recent if v == verdict) / len(self.recent)

    def _breach(self) -> str | None:
        t = self.thresholds
        # The dead streak is checked at ANY sample size: 25 consecutive domains
        # yielding nothing means the run is broken now, not eventually.
        if self.dead_streak >= t.max_dead_streak:
            return (
                f"{self.dead_streak} consecutive domains fetched nothing — "
                "network, DNS, or a rate-limit wall, not site variety"
            )
        if self.total < t.min_sample:
            return None
        w = len(self.recent)
        if self.window_rate("blocked") > t.max_blocked_rate:
            return (
                f"blocked rate {self.window_rate('blocked'):.0%} over "
                f"{t.max_blocked_rate:.0%} across the last {w} domains "
                "(R4 batches normally run ~12%) — likely being walled"
            )
        if self.window_rate("limited_data") > t.max_limited_data_rate:
            return (
                f"limited_data rate {self.window_rate('limited_data'):.0%} over "
                f"{t.max_limited_data_rate:.0%} across the last {w} domains "
                "— sampling is failing"
            )
        if self.window_rate("yes") < t.min_yes_rate:
            return (
                f"yes rate {self.window_rate('yes'):.0%} under {t.min_yes_rate:.0%} "
                f"across the last {w} domains — qualifier or input distribution defect"
            )
        rate = self.domains_per_minute()
        if rate is not None and rate < t.min_domains_per_minute:
            return (
                f"{rate:.1f} domains/min under {t.min_domains_per_minute:.1f} — "
                "the batch is not progressing fast enough to finish"
            )
        return None

    def drift_report(self) -> list[str]:
        """Per-verdict comparison against CAL2 #7 — the human-readable gate."""
        lines = [
            f"Batch: {self.total} domains · mean {self.elapsed_s / self.total:.1f}s/domain"
            + (f" · {self.domains_per_minute():.1f} domains/min"
               if self.domains_per_minute() is not None else "")
            if self.total else "Batch: 0 domains",
            "",
            "| verdict | this batch | share | CAL2 #7 | drift |",
            "|---------|-----------|-------|---------|-------|",
        ]
        for verdict in ("yes", "no", "ambiguous", "limited_data", "blocked"):
            n = self.counts.get(verdict, 0)
            share = self.rate(verdict)
            base = BASELINE[verdict]
            lines.append(
                f"| {verdict} | {n} | {share:.0%} | {base:.0%} | "
                f"{share - base:+.0%} |"
            )
        other = {k: v for k, v in self.counts.items() if k not in BASELINE}
        if other:
            lines.append(f"| (other) | {sum(other.values())} | | | {sorted(other)} |")
        if self.worst_streak:
            lines += ["", f"Longest run of domains fetching nothing: {self.worst_streak}"]
        if self.halted_reason:
            lines += ["", f"**HALTED — {self.halted_reason}**",
                      "Evidence rows are written per domain; rerun the same command to "
                      "resume with the remaining unqualified candidates."]
        return lines
