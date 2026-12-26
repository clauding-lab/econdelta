"""Notice when an official source has corrected a month we already hold.

REPORT ONLY: nothing here writes a stored value. Design:
docs/superpowers/specs/2026-12-26-world-bank-revisions-design.md
"""
from __future__ import annotations

import json
import logging
import math
import os
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timezone
from pathlib import Path
from typing import TextIO

from utils.notifier import notify

logger = logging.getLogger(__name__)

REVISED = "revised"
TOO_LARGE = "too large"
MISREAD = "possible misread"
UNUSABLE = "cannot compare"
NOT_PRINTED = "no longer printed"

_ROUNDING = 0.001  # sources print rounded values; 980.51 against 980.0 is not a revision
_MIN_MONTHS = 3  # fewer months than this cannot show a pattern
_SAME_SHIFT = 0.01
_SMALLEST_SHIFT = 0.01  # three small corrections always lie within a point of each other


@dataclass(frozen=True)
class Finding:
    metric_id: str
    as_of: date
    old: object
    new: float | None
    change_pct: float | None
    status: str


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) and value != 0 else None


def find_revisions(
    stored: Iterable[Mapping[str, object]],
    official: Mapping[str, Mapping[date, float | None]],
    *,
    limits: Mapping[str, float],
    source: str,
) -> list[Finding]:
    """Differences between stored rows and the source's current figures.

    Only rows carrying ``source`` are proposed: a hand repair carries its own
    label. Repaired rows still count as evidence when judging whether the file
    was misread. ``limits`` is the largest believable change per metric, as a
    fraction. An official value of None is a month the source no longer prints.
    """
    changes: dict[str, list[float]] = {}  # per metric, every month compared, unchanged ones as 0
    findings: list[Finding] = []
    for row in stored:
        metric_id, as_of = str(row["metric_id"]), date.fromisoformat(str(row["as_of"])[:10])
        if as_of not in official.get(metric_id, {}):
            continue
        new, old = official[metric_id][as_of], _number(row.get("value"))
        if new is None:
            held = row.get("value") if old is None else old
            finding = Finding(metric_id, as_of, held, None, None, NOT_PRINTED)
        elif old is None:
            finding = Finding(metric_id, as_of, str(row.get("value")), new, None, UNUSABLE)
        else:
            change = new / old - 1
            moved = abs(change) > _ROUNDING
            changes.setdefault(metric_id, []).append(change if moved else 0.0)
            if not moved:
                continue
            status = REVISED if abs(change) <= limits[metric_id] else TOO_LARGE
            finding = Finding(metric_id, as_of, old, new, round(change * 100, 2), status)
        if row.get("source") == source:
            findings.append(finding)

    misread = _misread_metrics(changes)
    return sorted(
        (
            replace(f, status=MISREAD) if f.metric_id in misread and f.change_pct is not None else f
            for f in findings
        ),
        key=lambda f: (f.metric_id, f.as_of),
    )


def _misread_metrics(changes: Mapping[str, list[float]]) -> set[str]:
    """Metrics whose changes look like a misread file rather than real corrections."""
    judged = {m: [c for c in all_ if c] for m, all_ in changes.items() if len(all_) >= _MIN_MONTHS}
    # Rows slipped by a month: every metric moves in most of its months.
    if len(judged) > 1 and all(len(moved) * 2 > len(changes[m]) for m, moved in judged.items()):
        return set(changes)
    # A new unit or base: one metric moves by the same proportion every time.
    return {
        m for m, moved in judged.items()
        if len(moved) >= _MIN_MONTHS
        and max(moved) - min(moved) <= _SAME_SHIFT
        and (min(moved) >= _SMALLEST_SHIFT or max(moved) <= -_SMALLEST_SHIFT)
    }


def _shown(value: object) -> str:
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def _already_reported(log_path: Path) -> dict[tuple[str, str], tuple]:
    """The latest finding per month that Discord accepted."""
    seen: dict[tuple[str, str], tuple] = {}
    if not log_path.exists():
        return seen
    for line in log_path.read_text(errors="replace").splitlines():
        try:
            record = json.loads(line)
            if record["notified"]:
                seen[(record["metric_id"], record["as_of"])] = (
                    record["old"], record["new"], record["status"],
                )
        except (ValueError, KeyError, TypeError):
            logger.warning("unreadable line in %s", log_path)
    return seen


def report_revisions(
    findings: list[Finding], *, log_path: Path, name: str, labels: Mapping[str, str]
) -> int:
    """Log each new finding with its old value and send one Discord message.

    Returns the number reported. A finding already accepted by Discord is not
    repeated; one it did not take is tried again on the next run.
    """
    seen = _already_reported(log_path)
    fresh = [
        f for f in findings
        if seen.get((f.metric_id, f.as_of.isoformat())) != (f.old, f.new, f.status)
    ]
    if not fresh:
        return 0
    lines = [
        f"{labels[f.metric_id]}, {f.as_of:%b %Y}: we hold {_shown(f.old)}"
        + (f", source now says {_shown(f.new)}" if f.new is not None else "")
        + (f" ({f.change_pct:+.1f}%)" if f.change_pct is not None else "")
        + ("" if f.status == REVISED else f" - {f.status}, check by hand")
        for f in fresh
    ]
    checked_at = datetime.now(timezone.utc).isoformat()

    def record(handle: TextIO, notified: bool) -> None:
        for f in fresh:
            entry = {
                **asdict(f), "as_of": f.as_of.isoformat(),
                "checked_at": checked_at, "notified": notified,
            }
            handle.write(json.dumps(entry) + "\n")
        handle.flush()

    log_path.parent.mkdir(parents=True, exist_ok=True)
    # Written before sending: if the log cannot be kept, the same message would
    # otherwise go out every night. Written again once Discord has taken it.
    with log_path.open("a") as handle:
        record(handle, notified=False)
        sent = notify(
            "info" if all(f.status == REVISED for f in fresh) else "warning",
            f"{name}: older months differ from the source",
            "Report only. Nothing was changed.\n" + "\n".join(lines),
        )
        if sent and os.environ.get("ECONDELTA_DRY_RUN", "0") != "1":
            record(handle, notified=True)
    return len(fresh)
