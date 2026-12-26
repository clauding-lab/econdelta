"""Notice when an official source has corrected a month we already hold.

REPORT ONLY: nothing here writes a stored value. Design:
docs/superpowers/specs/2026-12-26-world-bank-revisions-design.md
"""
from __future__ import annotations

import json
import logging
import math
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timezone
from pathlib import Path

from utils.notifier import notify

logger = logging.getLogger(__name__)

REVISED = "revised"
TOO_LARGE = "too large"
MISREAD = "possible misread"
UNUSABLE = "cannot compare"

_ROUNDING = 0.001  # sources print rounded values; 980.51 against 980.0 is not a revision
_MIN_MONTHS = 3  # fewer months than this cannot show a pattern
_SAME_SHIFT_POINTS = 1.0


@dataclass(frozen=True)
class Finding:
    metric_id: str
    as_of: date
    old: object
    new: float
    change_pct: float | None
    status: str


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) and value != 0 else None


def find_revisions(
    stored: Iterable[Mapping[str, object]],
    official: Mapping[str, Mapping[date, float]],
    *,
    limits: Mapping[str, float],
    source: str,
) -> list[Finding]:
    """Differences between stored rows and the source's current figures.

    Only rows carrying ``source`` are compared, so a hand repair (which carries
    its own label) is never proposed. ``limits`` is the largest believable
    change per metric, as a fraction.
    """
    compared: dict[str, int] = {}
    findings: dict[str, list[Finding]] = {}
    for row in stored:
        metric_id, as_of = str(row["metric_id"]), date.fromisoformat(str(row["as_of"])[:10])
        new = official.get(metric_id, {}).get(as_of)
        if new is None or row.get("source") != source:
            continue
        compared[metric_id] = compared.get(metric_id, 0) + 1
        old = _number(row.get("value"))
        if old is None:
            finding = Finding(metric_id, as_of, str(row.get("value")), new, None, UNUSABLE)
        else:
            change = new / old - 1
            if abs(change) <= _ROUNDING:
                continue
            status = REVISED if abs(change) <= limits[metric_id] else TOO_LARGE
            finding = Finding(metric_id, as_of, old, new, round(change * 100, 2), status)
        findings.setdefault(metric_id, []).append(finding)

    held = _misread_metrics(compared, findings)
    return [
        replace(f, status=MISREAD) if metric_id in held else f
        for metric_id in sorted(findings)
        for f in sorted(findings[metric_id], key=lambda item: item.as_of)
    ]


def _misread_metrics(
    compared: Mapping[str, int], findings: Mapping[str, list[Finding]]
) -> set[str]:
    """Metrics whose changes look like a misread file rather than real corrections."""
    judged = [m for m, count in compared.items() if count >= _MIN_MONTHS]
    # Rows slipped by a month: every metric moves in most of its months.
    if len(judged) > 1 and all(len(findings.get(m, [])) * 2 > compared[m] for m in judged):
        return set(findings)
    # A new unit or base: one metric moves by the same proportion every time.
    held = set()
    for metric_id, items in findings.items():
        changes = [f.change_pct for f in items if f.change_pct is not None]
        if len(changes) >= _MIN_MONTHS and max(changes) - min(changes) <= _SAME_SHIFT_POINTS:
            held.add(metric_id)
    return held


def _shown(value: object) -> str:
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def _already_reported(log_path: Path) -> dict[tuple[str, str], tuple]:
    """The latest finding per month that Discord accepted."""
    seen: dict[tuple[str, str], tuple] = {}
    if not log_path.exists():
        return seen
    for line in log_path.read_text().splitlines():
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
        f"{labels[f.metric_id]}, {f.as_of:%b %Y}: we hold {_shown(f.old)}, source now says {_shown(f.new)}"
        + (f" ({f.change_pct:+.1f}%)" if f.change_pct is not None else "")
        + ("" if f.status == REVISED else f" - {f.status}, check by hand")
        for f in fresh
    ]
    accepted = notify(
        "info" if all(f.status == REVISED for f in fresh) else "warning",
        f"{name}: older months differ from the source",
        "Report only. Nothing was changed.\n" + "\n".join(lines),
    )
    checked_at = datetime.now(timezone.utc).isoformat()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as handle:
        for f in fresh:
            record = {
                **asdict(f), "as_of": f.as_of.isoformat(),
                "checked_at": checked_at, "notified": accepted,
            }
            handle.write(json.dumps(record) + "\n")
    return len(fresh)
