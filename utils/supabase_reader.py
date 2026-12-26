"""PostgREST GET helpers for the briefing job.

The repo has no Supabase SELECT helper (utils/supabase_writer.py is POST/PATCH
only; opus_review.load_history reads LOCAL archive JSON). This module adds the
read side, mirroring the writer's style: accept a session= for injection, and
RAISE on failure (reads are load-bearing for the briefing — unlike run_logs
writes, they must not silently degrade).

Credential resolution is intentionally local (not imported from
supabase_writer): the writer's ``_resolve_credentials`` raises
``SupabaseWriteError``, which is the wrong error type for a read caller. The
reader owns ``_resolve_credentials`` here so a missing
``SUPABASE_URL``/``SUPABASE_SERVICE_ROLE_KEY`` surfaces as ``SupabaseReadError``,
keeping the read error contract clean for callers that catch it.
"""
from __future__ import annotations

import os
import re
from collections.abc import Iterable
from datetime import date, datetime, timezone
from typing import Any

import requests

_DEFAULT_TIMEOUT = 30


class SupabaseReadError(RuntimeError):
    """Raised when a PostgREST GET fails, returns non-2xx, or has no credentials."""


def _resolve_credentials(url: str | None, key: str | None) -> tuple[str, str]:
    """Resolve Supabase URL + key from kwargs or env, raising ``SupabaseReadError``.

    Mirrors ``supabase_writer._resolve_credentials`` but raises the read-side
    error type so a missing-credentials failure at read time is catchable by
    callers handling ``SupabaseReadError`` (not the writer's exception).
    """
    resolved_url = url or os.environ.get("SUPABASE_URL")
    resolved_key = (
        key
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_SERVICE_KEY")
    )
    if not resolved_url:
        raise SupabaseReadError("SUPABASE_URL not set in env or kwargs")
    if not resolved_key:
        raise SupabaseReadError(
            "SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_SERVICE_KEY) not set in env or kwargs"
        )
    return resolved_url.rstrip("/"), resolved_key


def _get(path: str, *, url: str | None, key: str | None,
         session: requests.Session | None, timeout: int = _DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    base_url, resolved_key = _resolve_credentials(url, key)
    endpoint = f"{base_url}/rest/v1/{path}"
    headers = {"apikey": resolved_key, "Authorization": f"Bearer {resolved_key}"}
    sess = session or requests.Session()
    try:
        resp = sess.get(endpoint, headers=headers, timeout=timeout)
    except requests.RequestException as e:
        raise SupabaseReadError(f"GET {path} network error: {e}") from e
    if resp.status_code not in (200, 206):
        raise SupabaseReadError(f"GET {path} returned HTTP {resp.status_code}: {resp.text[:200]}")
    return resp.json()


def get_metric_history(metric_id: str, *, days: int, url: str | None = None,
                       key: str | None = None, session: requests.Session | None = None) -> list[dict[str, Any]]:
    """Most-recent `days` rows for one metric, newest first."""
    path = f"metric_history?metric_id=eq.{metric_id}&order=as_of.desc&limit={days}"
    return _get(path, url=url, key=key, session=session)


def get_metric_history_monthly(metric_id: str, *, limit: int = 36, url: str | None = None,
                               key: str | None = None,
                               session: requests.Session | None = None) -> list[dict[str, Any]]:
    """Most-recent `limit` rows for one metric_id from ``metric_history_monthly``,
    newest first. Mirrors ``get_metric_history`` but targets the MONTHLY
    namespace (AGENTS.md landmine 20 -- a separate table from ``metric_history``).

    Used by APPEND-ONLY writers (``aggregate_latest._write_macro_monthly_append``,
    landmine 50) to check whether a given (metric_id, as_of) already has a row
    BEFORE writing -- so a live appender can never clobber a backfilled or
    previously-appended official value. Default limit of 36 (3 years of
    monthly rows) comfortably covers the append-only lookback these callers
    need without paging.
    """
    path = f"metric_history_monthly?metric_id=eq.{metric_id}&order=as_of.desc&limit={limit}"
    return _get(path, url=url, key=key, session=session)


def get_metric_history_monthly_at(metric_id: str, as_ofs: list[str], *, url: str | None = None,
                                  key: str | None = None,
                                  session: requests.Session | None = None) -> list[dict[str, Any]]:
    """The exact ``(metric_id, as_of)`` rows of ``metric_history_monthly`` -- no recency window.

    Write receipts read back precisely the keys they wrote, however old (an official
    backfill month can sit behind more than ``get_metric_history_monthly``'s newest 36).
    Each ``as_of`` must be an ISO date; anything else raises ``ValueError`` before any request.
    """
    days = sorted({date.fromisoformat(str(d)).isoformat() for d in as_ofs})
    if not days:
        return []
    path = f"metric_history_monthly?metric_id=eq.{metric_id}&as_of=in.({','.join(days)})"
    return _get(path, url=url, key=key, session=session)


_METRIC_ID = re.compile(r"[A-Za-z0-9_-]+")


def get_metric_history_at(keys: Iterable[tuple[str, str]], *, url: str | None = None,
                          key: str | None = None,
                          session: requests.Session | None = None,
                          timeout: int = _DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    """The exact ``(metric_id, as_of)`` rows of the DAILY ``metric_history`` -- one request, any age.

    Daily sibling of ``get_metric_history_monthly_at`` for receipts that read back the keys
    they wrote across several metrics at once (R2 fix H2: approved press overrides). The
    ``in.()`` x ``in.()`` filter can return pairs nobody asked for; only requested pairs are
    returned. An id PostgREST cannot list verbatim, or a non-ISO date, raises ``ValueError``
    before any request.
    """
    wanted = {(str(mid), date.fromisoformat(str(day)).isoformat()) for mid, day in keys}
    if not wanted:
        return []
    ids, days = sorted({mid for mid, _ in wanted}), sorted({day for _, day in wanted})
    unsafe = [mid for mid in ids if not _METRIC_ID.fullmatch(mid)]
    if unsafe:
        raise ValueError(f"metric id(s) cannot be read back by exact key: {len(unsafe)}")
    path = (f"metric_history?select=metric_id,as_of,value,source"
            f"&metric_id=in.({','.join(ids)})&as_of=in.({','.join(days)})")
    rows = _get(path, url=url, key=key, session=session, timeout=timeout)
    return [r for r in rows if (r.get("metric_id"), str(r.get("as_of"))[:10]) in wanted]


def get_recent_run_ok(source: str, *, within_hours: int, url: str | None = None,
                      key: str | None = None, session: requests.Session | None = None) -> bool:
    """True if the latest run_logs row for `source` with status='ok' started within the window.

    This is the anti-carry-forward signal: a fresh as_of can hide a dead parse,
    but a recent successful aggregate run cannot be faked.
    """
    path = f"run_logs?source=eq.{source}&status=eq.ok&order=started_at.desc&limit=1"
    rows = _get(path, url=url, key=key, session=session)
    if not rows:
        return False
    started = datetime.fromisoformat(rows[0]["started_at"])
    if started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    age_hours = (datetime.now(timezone.utc) - started).total_seconds() / 3600
    return age_hours <= within_hours


def get_recent_briefings(*, limit: int, url: str | None = None, key: str | None = None,
                         session: requests.Session | None = None) -> list[dict[str, Any]]:
    """The last `limit` briefings, newest first (for prompt context + open_threads)."""
    path = f"briefings?order=week_of.desc&limit={limit}"
    return _get(path, url=url, key=key, session=session)


def get_open_media_review(*, url: str | None = None, key: str | None = None,
                          session: "requests.Session | None" = None) -> list[dict[str, Any]]:
    """Rows still pending or recently rejected — used to dedup new candidates."""
    return _get(
        "media_review?select=metric_id,press_as_of,status&status=in.(pending,rejected)",
        url=url, key=key, session=session,
    )


def get_active_media_review(*, url: str | None = None, key: str | None = None,
                            session: "requests.Session | None" = None) -> list[dict[str, Any]]:
    """Approved or already-applied media overrides — the apply pass re-asserts
    these each aggregate run and checks whether BB's pipeline has superseded them."""
    return _get(
        "media_review?select=id,metric_id,parsed_value,parsed_as_of,press_value,"
        "press_as_of,kind,source_outlet,status&status=in.(approved,applied)",
        url=url, key=key, session=session,
    )


_FRESHNESS_PAGE_SIZE = 1000


def fetch_all_freshness_rows(
    table: str, *, url: str | None = None, key: str | None = None,
    session: requests.Session | None = None, page_size: int = _FRESHNESS_PAGE_SIZE,
) -> list[dict[str, Any]]:
    """Page through an entire history table → ``[{metric_id, as_of, ingested_at}]``.

    The freshness sentinel (E2.1) needs per-metric ``max(as_of)`` +
    ``max(ingested_at)`` across ``metric_history`` and ``metric_history_monthly``.
    Postgres/PostgREST caps a single response (default 1000 rows), so we page
    with limit/offset until a short page signals the end. Ordered by
    ``(metric_id, as_of)`` for deterministic paging. Runs in the sentinel's
    07:30-UTC window when no writer is active, so offset paging can't skip rows.

    Raises ``SupabaseReadError`` on any page failure — a partial read must not
    read as "everything is fresh".
    """
    rows: list[dict[str, Any]] = []
    offset = 0
    sess = session or requests.Session()
    while True:
        path = (
            f"{table}?select=metric_id,as_of,ingested_at"
            + (",source_as_of" if table == "metric_history_monthly" else "")
            +
            f"&order=metric_id.asc,as_of.asc&limit={page_size}&offset={offset}"
        )
        page = _get(path, url=url, key=key, session=sess)
        rows.extend(page)
        if len(page) < page_size:
            break
        offset += page_size
    return rows


_AUCTION_RESULTS_PAGE_SIZE = 1000


def get_auction_results_through(
    as_of: date, *, url: str | None = None, key: str | None = None,
    session: requests.Session | None = None, page_size: int = _AUCTION_RESULTS_PAGE_SIZE,
) -> list[dict[str, Any]]:
    """All ``auction_results`` rows with ``auction_date <= as_of``, newest
    first -- ``[{auction_date, tenor, cutoff}]``.

    Used by the yield-ladder monthly appender (Phase 2, AGENTS.md landmine
    51) to find the latest cutoff yield per tenor as of a given month-end:
    T-bill/T-bond tenors auction roughly monthly-to-quarterly (not every
    single month), so "the latest row on or before month-end" is what
    implements the carry-forward-across-months derivation rule -- callers
    take the FIRST row per tenor from this newest-first list.

    Pages with limit/offset like ``fetch_all_freshness_rows`` since
    PostgREST caps a single response. Raises ``SupabaseReadError`` on any
    page failure -- a partial read must never be silently treated as "this
    tenor has no auction history" (that would trip the all-or-nothing
    guard for a reason that has nothing to do with the data itself).

    Ordered by ``auction_date.desc, tenor.asc`` (2026-08-08 review M1) --
    ``auction_date`` alone is NOT a unique sort key (the table's primary
    key is ``(auction_date, tenor)``, and up to 8 tenors share the same
    date), so a plain ``order=auction_date.desc`` gives PostgREST no
    defined tie-break order for same-date rows. OFFSET pagination is only
    stable across pages when the ORDER BY is itself deterministic; without
    the tenor tiebreaker, rows sharing the page-boundary date could be
    silently dropped or duplicated once the table exceeds ``page_size``,
    exactly like an unstable sort losing rows across a paged scan.
    """
    rows: list[dict[str, Any]] = []
    offset = 0
    sess = session or requests.Session()
    as_of_iso = as_of.isoformat()
    while True:
        path = (
            "auction_results?select=auction_date,tenor,cutoff"
            f"&auction_date=lte.{as_of_iso}&order=auction_date.desc,tenor.asc"
            f"&limit={page_size}&offset={offset}"
        )
        page = _get(path, url=url, key=key, session=sess)
        rows.extend(page)
        if len(page) < page_size:
            break
        offset += page_size
    return rows
