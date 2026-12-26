"""World Bank price revisions are noticed and reported, never saved.

The workbook is a trimmed copy (columns and months only, values untouched) of the
file the World Bank updated on 2 December 2026, sha256 of the original:
d7a0549513bec7dc4e3d86973f9ff723082cfd045b2c4a3283b6a4088ecc4e14. STORED is what metric_history really held on 26 December 2026.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from scrapers import world_bank_pink_sheet as wb
from utils import revisions
from utils.revisions import find_revisions, report_revisions

WORKBOOK = (Path(__file__).parent / "fixtures/world_bank_pink_sheet_2026_12.xlsx").read_bytes()
SOURCE = "World Bank Pink Sheet"
LNG, PALM, WHEAT = "lng_price_usd_mmbtu", "palm_oil_price_usd_mt", "wheat_price_usd_mt"
MONTHS = [date(2025, 12, 31), date(2026, 6, 30), date(2026, 7, 31), date(2026, 8, 31),
          date(2026, 9, 30), date(2026, 10, 31), date(2026, 11, 30)]
HELD = {
    LNG: [11.06069456869, 12.83, 11.8, 13.94, 14.25, 16.59, 16.66],
    PALM: [980.51, 1105.0, 1101.0, 1117.0, 1180.0, 1120.0, 1086.0],
    WHEAT: [223.173702846, 237.5, 258.1, 263.2, 278.6, 260.3, 239.4],
}


def stored() -> list[dict]:
    return [
        {"metric_id": mid, "as_of": day.isoformat(), "value": value, "source": SOURCE}
        for mid, values in HELD.items() for day, value in zip(MONTHS, values)
    ]


def find(rows, official=None):
    return find_revisions(
        rows, official or wb.parse_recent_months(WORKBOOK), limits=wb.REVISION_LIMITS, source=SOURCE)


def test_reads_the_newest_twelve_months_of_each_price():
    official = wb.parse_recent_months(WORKBOOK)
    assert set(official) == {LNG, PALM, WHEAT}
    for months in official.values():
        assert (len(months), min(months), max(months)) == (12, date(2025, 12, 31), date(2026, 11, 30))
    assert official[LNG][date(2026, 9, 30)] == pytest.approx(16.26)


def test_finds_exactly_the_ten_real_revisions():
    found = {(f.metric_id, f.as_of): (f.new, f.status) for f in find(stored())}
    assert found == {
        (LNG, date(2025, 12, 31)): (11.32, "revised"),
        (LNG, date(2026, 6, 30)): (11.79, "revised"),
        (LNG, date(2026, 7, 31)): (13.85, "revised"),
        (LNG, date(2026, 8, 31)): (15.27, "revised"),
        (LNG, date(2026, 9, 30)): (16.26, "revised"),
        (LNG, date(2026, 10, 31)): (16.2, "revised"),
        (PALM, date(2026, 6, 30)): (1142.0, "revised"),
        (PALM, date(2026, 7, 31)): (1133.0, "revised"),
        (PALM, date(2026, 8, 31)): (1132.0, "revised"),
        (PALM, date(2026, 10, 31)): (1125.0, "revised"),
    }


def test_a_hand_repaired_row_is_never_proposed():
    rows = [{**r, "source": "World Bank (reviewed source repair)"} if r["metric_id"] == LNG else r
            for r in stored()]
    assert {f.metric_id for f in find(rows)} == {PALM}


@pytest.mark.parametrize(("metric_id", "factor", "status"), [
    (LNG, 1.24, "revised"), (LNG, 1.26, "too large"), (LNG, 0.74, "too large"),
    (WHEAT, 1.09, "revised"), (WHEAT, 1.11, "too large"), (PALM, 0.89, "too large"),
])
def test_a_change_above_the_limit_is_flagged_not_accepted(metric_id, factor, status):
    day = date(2026, 9, 30)
    row = {"metric_id": metric_id, "as_of": day.isoformat(), "value": 200.0, "source": SOURCE}
    (finding,) = find([row], {metric_id: {day: 200.0 * factor}})
    assert finding.status == status


def test_months_slipped_by_one_row_hold_the_whole_file():
    """Each price then looks like a plausible small change; only all of them moving gives it away."""
    official = wb.parse_recent_months(WORKBOOK)
    days = sorted(official[LNG])
    slipped = {m: {b: v[a] for a, b in zip(days, days[1:])} for m, v in official.items()}
    findings = find(stored(), slipped)
    assert findings and {f.status for f in findings} == {"possible misread"}


def test_one_price_rescaled_by_the_same_amount_is_held():
    official = wb.parse_recent_months(WORKBOOK)
    official[PALM] = {day: value * 1.0231 for day, value in zip(MONTHS, HELD[PALM])}
    status = {(f.metric_id, f.status) for f in find(stored(), official)}
    assert status == {(LNG, "revised"), (PALM, "possible misread")}


def test_missing_months_are_not_filled():
    rows = [r for r in stored() if r["as_of"] != "2026-09-30"]
    assert date(2026, 9, 30) not in {f.as_of for f in find(rows)}


@pytest.mark.parametrize("bad", [0, None, float("nan"), "n/a"])
def test_an_unusable_stored_value_is_reported_not_skipped(bad):
    rows = [{"metric_id": LNG, "as_of": "2026-09-30", "value": bad, "source": SOURCE}]
    (finding,) = find(rows)
    assert (finding.status, finding.change_pct) == ("cannot compare", None)


@pytest.fixture
def sent(monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(revisions, "notify", lambda *a, **k: calls.append(a) or True)
    return calls


def test_report_keeps_old_and_new_and_is_said_once(tmp_path, sent):
    log = tmp_path / "revisions/wb.jsonl"
    findings = find(stored())
    report_revisions(findings, log_path=log, name="World Bank prices", labels=wb._PLAIN_NAMES)
    report_revisions(findings, log_path=log, name="World Bank prices", labels=wb._PLAIN_NAMES)
    records = [r for r in map(json.loads, log.read_text().splitlines()) if r["notified"]]
    assert len(records) == 10 and len(sent) == 1
    first = next(r for r in records if (r["metric_id"], r["as_of"]) == (LNG, "2026-09-30"))
    assert (first["old"], first["new"], first["status"]) == (14.25, 16.26, "revised")
    assert "Nothing was changed" in sent[0][2]
    assert "Gas (LNG, $ per mmbtu), Sep 2026: we hold 14.25, source now says 16.26 (+14.1%)" in sent[0][2]


def test_report_repeats_until_discord_accepts_it(tmp_path, monkeypatch):
    answers, log = [False, True, True], tmp_path / "wb.jsonl"
    calls: list[int] = []
    monkeypatch.setattr(revisions, "notify", lambda *a, **k: calls.append(1) or answers.pop(0))
    for _ in range(3):
        report_revisions(find(stored()), log_path=log, name="World Bank prices", labels=wb._PLAIN_NAMES)
    assert len(calls) == 2


def test_held_findings_warn(tmp_path, sent):
    rows = [{"metric_id": LNG, "as_of": "2026-09-30", "value": 5.0, "source": SOURCE}]
    report_revisions(find(rows), log_path=tmp_path / "wb.jsonl", name="World Bank prices", labels=wb._PLAIN_NAMES)
    assert sent[0][0] == "warning"


@pytest.fixture
def nightly(monkeypatch, tmp_path, sent):
    saved: list[dict] = []
    monkeypatch.setattr(wb, "fetch_pink_sheet_bytes", lambda: WORKBOOK)
    monkeypatch.setattr(wb, "upsert_metric_history", lambda **k: saved.append(k) or 3)
    monkeypatch.setattr(wb, "verify_landed_count", lambda *a, **k: None)
    monkeypatch.setattr(wb, "REVISION_LOG", tmp_path / "wb.jsonl")
    monkeypatch.setattr(wb, "notify", lambda *a, **k: sent.append(a) or True)
    return saved


def test_nightly_run_saves_only_the_newest_month(nightly, sent, monkeypatch):
    asked: list = []
    monkeypatch.setattr(wb, "get_metric_history_at", lambda keys, timeout: asked.extend(keys) or stored())
    assert wb.main() == 0
    assert [(k["as_of"], set(k["data"])) for k in nightly] == [(date(2026, 11, 30), {LNG, PALM, WHEAT})]
    assert len(sent) == 1 and len(asked) == 33 and (LNG, "2026-11-30") not in asked


def test_a_failed_revision_check_does_not_fail_the_nightly_save(nightly, sent, monkeypatch):
    def broken(keys, timeout):
        raise RuntimeError("database not answering")
    monkeypatch.setattr(wb, "get_metric_history_at", broken)
    assert wb.main() == 0
    assert len(nightly) == 1 and sent[0][0] == "warning"


# --- Gaps found by the independent review, 26 December 2026 --------------------

SEP = date(2026, 9, 30)


@pytest.mark.parametrize(("cell", "status"), [
    ("27.86", "too large"), ("2786", "too large"), ("0", "too large"), ("…", "no longer printed"),
])
def test_a_gross_error_or_withdrawn_month_is_reported_not_dropped(monkeypatch, cell, status):
    """Such a month used to be discarded for being out of range, so only moderate errors showed."""
    real = wb._price_table

    def altered(*args):
        rows, columns, periods = real(*args)
        row = next(n for n, period in periods if period == "2026M09")
        return {**rows, row: {**rows[row], columns["Wheat, US SRW"]: cell}}, columns, periods

    monkeypatch.setattr(wb, "_price_table", altered)
    assert [(f.as_of, f.status) for f in find(stored()) if f.metric_id == WHEAT] == [(SEP, status)]


def test_repaired_rows_still_give_away_a_slipped_file():
    """They are never proposed, but they are evidence: without them too few months were left to judge."""
    fixed = {(f.metric_id, f.as_of): f.new for f in find(stored())}
    rows = [
        {**r, "value": fixed[key], "source": "World Bank (reviewed source repair)"}
        if (key := (r["metric_id"], date.fromisoformat(r["as_of"]))) in fixed else r
        for r in stored()
    ]
    assert find(rows) == []
    official = wb.parse_recent_months(WORKBOOK)
    days = sorted(official[LNG])
    for old, new in ((days, days[1:]), (days[1:], days)):
        slipped = {m: {b: v[a] for a, b in zip(old, new)} for m, v in official.items()}
        findings = find(rows, slipped)
        assert findings and {f.status for f in findings} == {"possible misread"}
        assert not {(f.metric_id, f.as_of) for f in findings} & set(fixed)


def test_small_changes_in_different_directions_are_real_corrections():
    official = {WHEAT: {day: value * factor for day, value, factor in
                        zip(MONTHS, HELD[WHEAT], (1.004, 0.996, 1.002, 1, 1, 1, 1))}}
    assert [f.status for f in find(stored(), official)] == ["revised"] * 3


def report(findings, log):
    return report_revisions(findings, log_path=log, name="World Bank prices", labels=wb._PLAIN_NAMES)


def test_a_second_correction_is_announced_and_the_first_stays_on_record(tmp_path, sent):
    log, row = tmp_path / "wb.jsonl", [r for r in stored() if (r["metric_id"], r["as_of"]) == (LNG, "2026-09-30")]
    report(find(row, {LNG: {SEP: 15.0}}), log)
    report(find(row, {LNG: {SEP: 16.26}}), log)
    assert len(sent) == 2
    records = [json.loads(line) for line in log.read_text().splitlines()]
    assert [r["new"] for r in records if r["notified"]] == [15.0, 16.26]


def test_a_damaged_log_line_does_not_stop_the_check(tmp_path, sent):
    log = tmp_path / "wb.jsonl"
    report(find(stored()), log)
    log.write_bytes(log.read_bytes() + b'{"metric_id": "lng\n\xff\xfe\n[]\n')
    assert report(find(stored()), log) == 0
    assert len(sent) == 1


def test_nothing_is_sent_when_it_cannot_be_logged(tmp_path, sent):
    """Sending first meant an unwritable log repeated the message every night."""
    (tmp_path / "blocked").write_text("a file where the folder should be")
    with pytest.raises(OSError):
        report(find(stored()), tmp_path / "blocked/wb.jsonl")
    assert sent == []


def test_a_dry_run_does_not_silence_the_real_message(tmp_path, sent, monkeypatch):
    monkeypatch.setenv("ECONDELTA_DRY_RUN", "1")
    report(find(stored()), tmp_path / "wb.jsonl")
    monkeypatch.setenv("ECONDELTA_DRY_RUN", "0")
    assert report(find(stored()), tmp_path / "wb.jsonl") == 10


def test_a_suspect_figure_is_marked_in_the_message(tmp_path, sent):
    rows = [{"metric_id": WHEAT, "as_of": "2026-09-30", "value": 100.0, "source": SOURCE}]
    report(find(rows), tmp_path / "wb.jsonl")
    assert sent[0][2].endswith("source now says 278.60 (+178.6%) - too large, check by hand")
    report(find(rows, {WHEAT: {SEP: None}}), tmp_path / "wb.jsonl")
    assert sent[1][2].endswith("we hold 100.00 - no longer printed, check by hand")


def test_a_reading_fault_in_the_check_does_not_fail_the_nightly_save(nightly, sent, monkeypatch):
    monkeypatch.setattr(wb, "parse_recent_months", lambda content: 1 / 0)
    assert wb.main() == 0
    assert len(nightly) == 1 and sent[0][0] == "warning"


def test_the_database_read_cannot_use_up_the_jobs_time(nightly, monkeypatch):
    seen: list = []
    monkeypatch.setattr(wb, "get_metric_history_at", lambda keys, timeout: seen.append(timeout) or [])
    assert wb.main() == 0
    assert seen == [10]


def test_a_disk_that_fills_up_stops_the_message(tmp_path, sent, monkeypatch):
    """Opening a file can succeed on a full disk; it is the write that fails."""
    class Full:
        def __enter__(self): return self
        def __exit__(self, *exc): return False
        def write(self, text): return len(text)
        def flush(self): raise OSError("No space left on device")

    monkeypatch.setattr(Path, "open", lambda self, *a, **k: Full())
    with pytest.raises(OSError):
        report(find(stored()), tmp_path / "wb.jsonl")
    assert sent == []


@pytest.mark.parametrize(("factors", "status"), [
    ((0.95, 0.952, 0.955), "possible misread"),   # rescaled downwards
    ((0.95, 0.965, 0.98), "revised"),             # real corrections differ in size
    ((1.004, 1.005, 1.006), "revised"),           # too small to be a new unit
])
def test_what_counts_as_a_rescaled_price(factors, status):
    """Three months are enough to judge; a slip needs a second price, so only the rescale rule applies."""
    official = {PALM: {d: v * f for d, v, f in zip(MONTHS, HELD[PALM], factors)}}
    assert [f.status for f in find(stored(), official)] == [status] * 3


def test_half_the_months_changing_is_not_a_slip():
    official = {
        PALM: {d: v * f for d, v, f in zip(MONTHS, HELD[PALM], (1.02, 1.05, 1, 1))},
        WHEAT: {d: v * f for d, v, f in zip(MONTHS, HELD[WHEAT], (1.02, 1.05, 1, 1))},
    }
    assert {f.status for f in find(stored(), official)} == {"revised"}


def test_the_time_limit_reaches_the_request():
    from unittest.mock import MagicMock

    from utils.supabase_reader import get_metric_history_at
    session = MagicMock()
    session.get.return_value = MagicMock(status_code=200, json=lambda: [])
    get_metric_history_at([(LNG, "2026-09-30")], url="https://x.test", key="k", session=session, timeout=10)
    assert session.get.call_args.kwargs["timeout"] == 10
