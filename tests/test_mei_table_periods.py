"""Import categories and excess liquidity are dated by their OWN table heading.

Both were read by an LLM and dated by the issue's cover month. BB prints the
import table one month behind the cover and the liquidity table one to five
months behind, so 27.245 (July-October) was stored as 30 November, and one end
August liquidity figure was stored as both 30 September and 31 October.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from fetchers.base import FetchResult
from parsers.base import ParseError
from parsers.mei_observation import MeiObservationParser, _select_observation

ROOT = Path(__file__).resolve().parents[1]
PDFS = ROOT / "tests/_pdfs"
REGISTRY = {i["id"]: i for i in json.loads((ROOT / "config/sources-v3.json").read_text())["indicators"]}
IMPORTS = "categorywise_fy_import_breakdown"
LIQUIDITY = "excess_liquid_asset_total_minimum"


def _artifact(name: str) -> FetchResult:
    return FetchResult(
        indicator_id="test_mei", artifact_path=PDFS / f"bb_mei_2026_{name}.pdf", artifact_type="pdf",
        fetched_at=datetime(2026, 12, 26, tzinfo=timezone.utc),
        source_url="https://www.bb.org.bd/mei.pdf", sha256="0" * 64, cache_hit=False,
    )


def _read(indicator_id: str, name: str):
    """Read a real BB page with the registry's own selector."""
    entry = REGISTRY[indicator_id]
    assert entry["parse"]["deterministic"] == "mei_observation"
    return MeiObservationParser().parse(_artifact(name), entry["fetch"]["task"])


@pytest.mark.parametrize(
    ("issue", "value", "period", "status"),
    [
        ("june_p26", 67.7276, date(2026, 5, 31), "provisional"),      # current year on the LEFT
        ("july_p25", 75.24013, date(2026, 6, 30), "provisional"),     # a complete year: "FY26P"
        ("august_p25", 6.78199, date(2026, 7, 31), "provisional"),    # one month: "July FY27P"
        ("november_p25", 27.245, date(2026, 10, 31), "provisional"),  # current year on the RIGHT
    ],
)
def test_import_total_is_dated_by_the_months_it_covers(issue, value, period, status):
    result = _read(IMPORTS, issue)
    assert result.value == pytest.approx(value)
    assert (result.source_as_of, result.unit, result.release_status) == (period, "USD billion", status)


@pytest.mark.parametrize(
    ("issue", "value", "period"),
    [
        ("june_p8", 660_433.39 - 323_586.24, date(2026, 5, 31)),
        ("july_p7", 741_502.43 - 326_964.98, date(2026, 6, 30)),
        ("october_p7", 781_214 - 339_260, date(2026, 8, 31)),   # reprints August under an October cover
        ("november_p7", 828_192 - 347_750, date(2026, 10, 31)),
    ],
)
def test_excess_liquidity_is_dated_by_the_month_its_table_names(issue, value, period):
    result = _read(LIQUIDITY, issue)
    assert result.value == pytest.approx(value)
    assert (result.source_as_of, result.unit, result.release_status) == (period, "BDT crore", "provisional")


def test_liquidity_and_deposits_from_one_issue_share_a_date():
    """slr_utilisation_pct is only derived when both inputs share a date; the
    late stamp left it unpublished from 19 October 2026."""
    assert _read(LIQUIDITY, "july_p7").source_as_of == _read("deposits_of_the_system", "july_p5").source_as_of


@pytest.mark.parametrize("indicator_id", [IMPORTS, LIQUIDITY])
def test_registry_entry_never_asks_an_llm(indicator_id):
    """The LLM path is what dated these by the cover month."""
    assert "llm_prompt" not in REGISTRY[indicator_id]["parse"]


@pytest.mark.parametrize(
    ("indicator_id", "issue", "day"), [(IMPORTS, "november_p25", 30), (LIQUIDITY, "november_p7", 30)],
)
def test_a_period_that_has_not_ended_yet_is_refused(indicator_id, issue, day):
    early = replace(_artifact(issue), fetched_at=datetime(2026, 10, day, tzinfo=timezone.utc))
    with pytest.raises(ParseError, match="2026-10-31 is after the fetch"):
        MeiObservationParser().parse(early, REGISTRY[indicator_id]["fetch"]["task"])


def _changed(table: list[list[object]], changes: dict[tuple[int, int], object]) -> list[list[object]]:
    out = [list(row) for row in table]
    for (row, column), value in changes.items():
        out[row][column] = value
    return out


def _imports_table() -> list[list[object]]:
    return [
        ["(Million USD)", None, None, None, None],
        ["Particulars", "July-October,\nFY26", "July-October,\nFY27P", "Changes", None],
        [None, None, None, "In amount", "In percent"],
        ["Food Grains", "641", "615", "-25", "-3.93"],
        ["TOTAL", "23327", "27245", "3918", "16.80"],
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {(1, 2): "July-October"},              # current column lost its fiscal year
        {(1, 2): "Jul-Oct, FY27P"},            # wording we cannot read
        {(1, 2): "July-October, FY26"},        # both columns claim the same period
        {(1, 2): "July-October, FY28P"},       # columns are not one year apart
        {(1, 2): "July-September, FY27P"},     # columns cover different months
        {(1, 3): "July-October, FY28"},        # a third dated column
        {(0, 0): "(Crore Taka)"},              # unit not proven
        {(4, 0): "Sub-total"},                 # no total row
        {(3, 0): "TOTAL"},                     # two total rows
        {(4, 2): "27 245"},                    # a split number would read as 27
        {(4, 2): None},
    ],
)
def test_import_total_refuses_rather_than_guessing(changes):
    selector = json.loads(REGISTRY[IMPORTS]["fetch"]["task"])
    assert _select_observation(_imports_table(), selector=selector).value == pytest.approx(27.245)
    with pytest.raises(ParseError):
        _select_observation(_changed(_imports_table(), changes), selector=selector)


def _liquidity_table() -> list[list[object]]:
    return [
        ["(Crore Taka)"] + [None] * 8,
        ["Bank group", "End June 2026", "End October 2026P"] + [None] * 6,
        [None, None, "Cash in Tills +", "Balances with Bangladesh Bank", None, None,
         "Unencumbered\nApproved\nSecurities", "Total Liquid\nAssets", "Minimum\nRequired\nLiquid Assets1/"],
        [None, "Total Liquid\nAssets", None, "Local\nCurrency", "Foreign\nCurrency", "Total", None, None, None],
        ["Foreign Banks", "42266", "649", "5632", "3812", "9444", "36783", "46877", "16582"],
        ["Total", "741502", "33791", "100567", "15729", "116296", "678105", "828192", "347750"],
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {(1, 2): "October 2026"},                 # not an "end <month>" heading
        {(1, 2): "End October"},                  # lost its year
        {(1, 2): "End June 2026"},                # both headings name one month
        {(1, 2): "End October 2025P"},            # current column older than the comparison
        {(1, 5): "End November 2026P"},           # a third dated heading
        {(0, 0): "(Million USD)"},                # unit not proven
        {(2, 7): "Total Assets"},                 # columns moved or renamed
        {(2, 8): "Total Liquid\nAssets"},         # two candidates for one column
        {(5, 0): "Grand sum"},                    # no total row
        {(4, 0): "Total"},                        # two total rows
        {(5, 8): "347 750"},                      # a split number
        {(5, 7): "N/A"},
    ],
)
def test_excess_liquidity_refuses_rather_than_guessing(changes):
    selector = json.loads(REGISTRY[LIQUIDITY]["fetch"]["task"])
    assert _select_observation(_liquidity_table(), selector=selector).value == pytest.approx(480_442)
    with pytest.raises(ParseError):
        _select_observation(_changed(_liquidity_table(), changes), selector=selector)


@pytest.mark.parametrize("metric_id", [LIQUIDITY, "banking_excess_liquid"])
def test_normal_publication_lag_is_not_reported_as_stale(metric_id):
    """BB's November issue arrived 23 December carrying end-October liquidity,
    and the October issue still carried end August. Honest dates must not alarm
    on arrival, but a dead source must."""
    from sentinel.cadence import load_cadence_map, resolve_cadence
    from sentinel.freshness import is_breach
    cadence = resolve_cadence(metric_id, load_cadence_map())
    assert not is_breach(date(2026, 10, 31), cadence, date(2026, 12, 26))
    assert not is_breach(date(2026, 8, 31), cadence, date(2026, 12, 22))
    assert is_breach(date(2026, 8, 31), cadence, date(2027, 3, 1))
