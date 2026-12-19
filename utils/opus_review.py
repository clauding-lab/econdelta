"""Opus 4.6 high-effort review of aggregated latest.json before commit.

Compares today's proposed `data` dict against the last N days of latest.json
files (archived at /home/.../econdelta/data/archive/latest_YYYY-MM-DD.json),
looking for missing indicators, anomalous values, and structural drift.

Returns a structured verdict. On any operational error (binary missing,
timeout, malformed output) the verdict defaults to status="ok" with a
review_skipped reason — a broken review tool must never block publication.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import subprocess
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from utils.observations import WRITER_CONFIRMATION_IDS

logger = logging.getLogger("opus_review")

REVIEW_PROMPT = """You are reviewing today's Bangladesh economic indicators data file (latest.json) before it ships to a daily brief read by senior bankers at IDLC Finance PLC.

Your job: identify any issues that would make today's data unsafe to publish.

Look for, in order of severity:
1. MISSING DATA — indicators with non-null values in the historical days but null/zero today (excluding Friday-Saturday weekend closures for trading-day indicators like dsex/advancing/declining).
2. ANOMALIES — values that move more than 5 percent day-over-day for stable indicators (FX rates, inflation, reserves, policy rate), or more than 50 percent for volatile ones (trading volumes, commodity intra-day moves).
3. STRUCTURAL DRIFT — large unexpected indicator additions or removals.
4. INTERNAL INCONSISTENCY — e.g., usd_bdt_mid disagreeing materially with the average of usd_bdt_buy and usd_bdt_sell; broad_money lower than reserve_money.

Bangladesh-context calibration:
- USD/BDT typically moves under 0.5 percent per day under managed float; more than 2 percent in a day is suspicious.
- DSE indices closed Friday and Saturday (weekend) — null/zero values on those days are correct.
- Bangladesh Bank monthly indicators (BoP, GDP, inflation) only update once a month; same value across many days is normal for these.
- Reserves typically change by under 1 percent week-over-week.
- **Bangladesh's fiscal year runs 1 July to 30 June.** The indicators listed under
  FISCAL-YEAR-TO-DATE SERIES below are cumulative running totals for the fiscal year.
  They restart near zero every 1 July, so the first figures of a new fiscal year are a
  small fraction of the previous year's closing total. Each one is listed with the
  publication date of today's figure ("reporting <date>"); when that date falls in
  July, August, September or October, a 55-98 percent DROP against the prior days of
  history is the annual reset, not an anomaly. Two things follow: the drop appears
  suddenly (the new figure lands the day the source publishes it, days or weeks after
  1 July), and the prior days of history will still show the old fiscal year's much
  larger total, so "collapsed after N days of stable values" is exactly what a correct
  reset looks like. Within a single fiscal year these series can only rise; a drop
  between two figures that both report the SAME fiscal year is a real problem.
  Report a reset in the normal way if you still think it is wrong — an id you list is
  re-checked downstream against the publication dates and the size of the drop, and a
  genuine reset is dropped there. What you must NOT do is omit an id you have doubts
  about, or fold a doubt about one of these into a complaint about a different
  indicator: an id that reaches that downstream check under a name it cannot map is
  treated as an untrustworthy verdict and blocks the whole day's publication.
- The indicators listed under INDICATORS WITHHELD BY THE PIPELINE TODAY below appear
  in the history but are absent today on purpose. Their source has kept failing, the
  pipeline republished the last good reading for as long as its hold-over window
  allows, and it has now stopped rather than keep printing an old number. That
  absence is already known and alerted on, and by itself it is not
  publication-blocking. Report one in the normal way if you judge it matters: every
  id you list is re-checked downstream against the pipeline's own record of what it
  withheld. This note is only about the ids on that list; judge any other absence
  exactly as you would have without it.

Return ONLY a single JSON object, no commentary, no code fences. Schema:
{{
  "status": "ok" | "reject",
  "reason": "1-line summary",
  "missing": ["indicator_id", ...],
  "anomalies": [
    {{"indicator": "id", "today": value, "recent_median": value, "comment": "1-line"}}
  ],
  "confidence": 0.0
}}

Use status="reject" only when there are real publication-blocking concerns.
Mild data drift, weekend closures, and same-value-as-yesterday for monthly
indicators are all OK and should produce status="ok".

Today's date (UTC): {today_str}

FISCAL-YEAR-TO-DATE SERIES (cumulative; reset every 1 July — see the calibration note above):
{cumulative_block}

INDICATORS WITHHELD BY THE PIPELINE TODAY (source failed beyond the hold-over window):
{withheld_block}

TODAY'S PROPOSED DATA (the `.data` block of latest.json):
{today_json}

LAST {n_days} DAYS OF HISTORICAL DATA (oldest first):
{history_json}
"""


def _truncate(s: str, max_chars: int) -> str:
    """Return s if shorter than max_chars; otherwise truncate with a marker."""
    if len(s) <= max_chars:
        return s
    return s[:max_chars] + f"\n... [truncated, original {len(s)} chars]"


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Pull the first {...} JSON object out of a possibly noisy LLM response."""
    text = text.strip()
    if text.startswith("```"):
        # Strip ``` json ... ``` fences
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```\s*$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to greedy match of outermost {...}
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None


def _skipped_verdict(reason: str) -> dict[str, Any]:
    return {"status": "ok", "reason": f"review_skipped: {reason}", "skipped": True}


def _decode_verdict_shape(value: object) -> dict[str, Any]:
    """Validate reviewer output without turning malformed rejects into approval."""
    if not isinstance(value, dict):
        return _skipped_verdict("invalid_verdict_shape")
    status = value.get("status")
    if not isinstance(status, str) or status not in {"ok", "reject"}:
        return _skipped_verdict("invalid_verdict_shape")
    reason = value.get("reason")
    missing = value.get("missing")
    anomalies = value.get("anomalies")
    confidence = value.get("confidence")
    shape_ok = (
        isinstance(reason, str)
        and isinstance(missing, list)
        and all(isinstance(item, str) and item for item in missing)
        and isinstance(anomalies, list)
        and all(
            isinstance(item, dict)
            and isinstance(item.get("indicator"), str)
            and bool(item["indicator"])
            for item in anomalies
        )
        and isinstance(confidence, (int, float))
        and not isinstance(confidence, bool)
        and math.isfinite(confidence)
        and 0 <= confidence <= 1
    )
    if shape_ok:
        return {**value, "reason": reason, "missing": missing, "anomalies": anomalies}
    if status == "reject":
        # Preserve an explicit rejection with an unmappable id so aggregation
        # hard-holds rather than guessing what the malformed result intended.
        return {
            "status": "reject",
            "reason": "review rejection has unmappable fields",
            "missing": [""],
            "anomalies": [],
            "unmappable": True,
        }
    return _skipped_verdict("invalid_verdict_shape")


def review_data(
    today_data: dict[str, Any],
    history: list[dict[str, Any]],
    *,
    cumulative_ids: Iterable[str] | None = None,
    source_as_of_map: Mapping[str, Any] | None = None,
    expired_ids: Iterable[str] | None = None,
    binary: str | None = None,
    model: str = "claude-opus-4-8",
    timeout_s: int = 600,
) -> dict[str, Any]:
    """Submit today's data + history to Opus for review.

    Returns a verdict dict. On any operational error returns
    {"status": "ok", "reason": "review_skipped: <err>"} so the review tool
    being broken never blocks the brief from publishing.
    """
    binary = binary or os.environ.get("CLAUDE_BINARY", "claude")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_json = _truncate(json.dumps(today_data, indent=2, default=str), 50_000)
    history_json = _truncate(json.dumps(history, indent=2, default=str), 200_000)
    # Named explicitly rather than described, so the reviewer never has to infer
    # "is this one cumulative?" from an indicator id. The list is the registry's
    # own `cumulative` flag — the same flag the deterministic guards read — so
    # the prompt and the code can never drift apart on which series these are.
    ids = sorted(cumulative_ids or ())
    as_of = source_as_of_map or {}

    def _line(i: str) -> str:
        # The month qualifier in the calibration note is unevaluable without
        # this: the reviewer sees `.data`, which is bare id→number, while
        # `source_as_of` lives in `.domains` and load_history() strips it. It
        # was being asked to judge "a value reporting July" against data that
        # never says what period any figure reports.
        d = as_of.get(i)
        return f"- {i}" + (f" — today's figure reports {d}" if d else "")

    cumulative_block = (
        "\n".join(_line(i) for i in ids)
        if ids
        else "(none declared for this run)"
    )

    # Same principle as the cumulative block: name the ids from the run's own
    # record so the prompt and the code-side excuse cannot drift apart.
    withheld = sorted(expired_ids or ())
    withheld_block = "\n".join(f"- {i}" for i in withheld) if withheld else "(none this run)"

    prompt = REVIEW_PROMPT.format(
        today_str=today_str,
        cumulative_block=cumulative_block,
        withheld_block=withheld_block,
        today_json=today_json,
        n_days=len(history),
        history_json=history_json,
    )

    try:
        result = subprocess.run(
            [
                binary, "--print",
                "--model", model,
                "--no-session-persistence",
                "--tools", "",
                # Block MCP-plugin loading. Without this, a stray plugin
                # installed in ~/.claude/plugins/ can hijack stdout on this
                # ~250KB-of-scraped-content review call. Mirrors the fix in
                # claude_max/max_client.py — keeps all claude-CLI call sites
                # in lockstep.
                "--strict-mcp-config",
                "--permission-mode", "bypassPermissions",
            ],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        logger.warning("opus review unavailable: %s", e)
        return {"status": "ok", "reason": f"review_skipped: {type(e).__name__}", "skipped": True}

    # NOTE: these two warnings are candidates for wrap_run's ring buffer ->
    # PUBLIC run_logs.error (utils/run_log_capture.py). scrub_secrets() is
    # pattern-based, not allow-list based, and nothing here controls what
    # the `claude` CLI prints to stdout/stderr.
    if result.returncode != 0:
        logger.warning("opus review exit %d: %s", result.returncode, result.stderr.strip()[:200])
        return {
            "status": "ok",
            "reason": f"review_skipped: claude_exit_{result.returncode}",
            "skipped": True,
        }

    verdict = _extract_json_object(result.stdout)
    if verdict is None:
        logger.warning("opus review output not parseable: %s", result.stdout[:300])
        return {"status": "ok", "reason": "review_skipped: malformed_output", "skipped": True}

    verdict = _decode_verdict_shape(verdict)
    if verdict.get("skipped"):
        logger.warning("opus review verdict skipped: %s", verdict["reason"])
    return verdict


def archive_latest(latest_path: Path, archive_dir: Path) -> Path | None:
    """Copy latest.json to archive/latest_<UTC-date>.json (overwrites same-day).

    Returns the archive path on success, None on failure (logged, not raised).
    """
    if not latest_path.exists():
        return None
    archive_dir.mkdir(parents=True, exist_ok=True)
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    dst = archive_dir / f"latest_{today_utc}.json"
    try:
        dst.write_bytes(latest_path.read_bytes())
        return dst
    except OSError as e:
        logger.warning("archive write failed: %s", e)
        return None


def load_history(archive_dir: Path, days: int = 5) -> list[dict[str, Any]]:
    """Load up to `days` most recent archived latest.json files.

    Each loaded file is reduced to its `.data` dict plus the publication dates
    behind it — Opus does not need the freshness/alerts blocks or the full
    per-indicator provenance in `.domains`.

    ``source_as_of`` is harvested OUT of `.domains` and flattened alongside the
    values (28 of 59 indicators carry one). Dropping it entirely, as this
    function used to, left every consumer unable to tell which PERIOD a
    historical figure describes — so a fiscal-year-to-date total that restarted
    on 1 July was indistinguishable from one that collapsed, both for the
    reviewer reading this prompt and for the code that overrides its verdict.
    Value and date must travel together or they can be read off different days.
    See landmine 57.
    """
    if not archive_dir.exists():
        return []
    candidates = sorted(archive_dir.glob("latest_*.json"))[-days:]
    out: list[dict[str, Any]] = []
    for p in candidates:
        try:
            blob = json.loads(p.read_text())
        except (json.JSONDecodeError, OSError):
            continue
        as_of: dict[str, str] = {}
        for block in (blob.get("domains") or {}).values():
            if not isinstance(block, dict):
                continue
            for iid, entry in block.items():
                if isinstance(entry, dict) and entry.get("source_as_of"):
                    as_of[iid] = str(entry["source_as_of"])
        observations = blob.get("observations")
        if not isinstance(observations, dict) or not observations:
            observations = {}
            # Pre-E1 archives can be decoded only where the individual domain
            # snapshot has a genuine source_as_of matching its own scalar.
            updated_at = blob.get("updated_at")
            for block in (blob.get("domains") or {}).values():
                if not isinstance(block, dict):
                    continue
                for iid, entry in block.items():
                    if not isinstance(iid, str) or not isinstance(entry, dict):
                        continue
                    source_date = entry.get("source_as_of")
                    value = entry.get("value")
                    data = blob.get("data")
                    if (
                        not isinstance(source_date, str)
                        or not source_date
                        or not isinstance(data, dict)
                        or iid not in data
                    ):
                        continue
                    if data.get(iid) != value:
                        continue
                    raw_quality = entry.get("quality", "verified")
                    if (
                        not isinstance(raw_quality, str)
                        or raw_quality not in {"verified", "held"}
                    ):
                        continue
                    raw_basis = entry.get("date_basis")
                    if raw_basis is not None and (
                        not isinstance(raw_basis, str)
                        or raw_basis not in {"observation", "writer_confirmation"}
                    ):
                        continue
                    if iid in WRITER_CONFIRMATION_IDS:
                        # These rows confirm that a standing rate was re-read;
                        # their date is never the MPC decision date.
                        date_basis = "writer_confirmation"
                    elif raw_basis is None:
                        date_basis = "observation"
                    else:
                        date_basis = raw_basis
                    evidence = entry.get("evidence") or entry.get("_artifact_sha256") or (
                        f"Recovered from dated archive domain snapshot for {iid}"
                    )
                    raw_release_status = entry.get("release_status", "unknown")
                    release_status = (
                        raw_release_status
                        if isinstance(raw_release_status, str)
                        and raw_release_status in {"final", "provisional", "unknown"}
                        else "unknown"
                    )
                    observations[iid] = {
                        "metric_id": iid,
                        "value": value,
                        "as_of": str(source_date),
                        "unit": entry.get("unit") or "unknown",
                        "source": entry.get("source") or iid,
                        "source_url": entry.get("source_url"),
                        "captured_at": entry.get("scraped_at") or updated_at,
                        "quality": raw_quality,
                        "date_basis": date_basis,
                        "evidence": str(evidence),
                        "dependencies": [],
                        "release_status": release_status,
                    }
        out.append({
            "updated_at": blob.get("updated_at"),
            "data": blob.get("data", {}),
            "source_as_of": as_of,
            "observations": observations,
        })
    return out
