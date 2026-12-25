"""Source-period contracts for the captured June and July 2026 MEI issues."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from fetchers.base import FetchResult
from parsers.base import ParseError
from parsers.mei_observation import MeiObservationParser
from parsers.periods import fy_month_end

ROOT = Path(__file__).resolve().parents[1]
JULY = ROOT / "tests/_pdfs/bb_mei_2026_july.pdf"
JUNE = ROOT / "tests/_pdfs/bb_mei_2026_june.pdf"


def artifact(path: Path) -> FetchResult:
    return FetchResult(
        indicator_id="test_mei", artifact_path=path, artifact_type="pdf",
        fetched_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
        source_url="https://www.bb.org.bd/mei.pdf", sha256="0" * 64, cache_hit=False,
    )


def instruction(**values: object) -> str:
    return json.dumps(values)


def parse(path: Path, **values: object):
    return MeiObservationParser().parse(artifact(path), instruction(**values))


@pytest.mark.parametrize(
    ("row", "unit", "expected"),
    [
        ("B. Deposits of the banking system", "BDT crore", 2_079_911.1),
        ("A. Currency outside banks", "BDT crore", 336_375.2),
    ],
)
def test_july_mei_selects_june_stock_column_with_value_period_and_unit(row, unit, expected):
    result = parse(
        JULY, table="money_credit", row=row, column="latest_month", unit=unit,
    )
    assert (result.value, result.source_as_of, result.unit) == (
        expected, date(2026, 6, 30), unit,
    )
    assert result.release_status == "provisional"


@pytest.mark.parametrize(
    ("row", "unit", "expected"),
    [
        ("B. Deposits held with BB", "BDT crore", 106_100.1),
        ("Money multiplier", "ratio", 5.07),
    ],
)
def test_july_mei_reserve_table_uses_its_own_unit_and_period(row, unit, expected):
    result = parse(JULY, table="reserve_money", row=row, column="latest_month", unit=unit)
    assert (result.value, result.source_as_of, result.unit) == (
        expected, date(2026, 6, 30), unit,
    )


@pytest.mark.parametrize(
    ("column", "expected"),
    [("Import LCs opening", 6_198.59), ("Import LCs settlement", 7_116.88)],
)
def test_july_mei_latest_lc_month_excludes_annual_total(column, expected):
    result = parse(
        JULY, table="imports_lc", row="latest_month", column=column, unit="USD million",
    )
    assert (result.value, result.source_as_of, result.unit) == (
        expected, date(2026, 6, 30), "USD million",
    )


@pytest.mark.parametrize(
    ("column", "expected"),
    [
        ("banking system", 165_538.20),
        ("non-bank", -847.17),
        ("Total net domestic financing", 164_691.03),
        ("Net foreign financing", 57_743.60),
    ],
)
def test_july_mei_financing_selects_fy26_observed_row_not_budget_target(column, expected):
    result = parse(
        JULY, table="deficit_financing", row="latest_fy", column=column,
        unit="BDT crore cumulative",
    )
    assert (result.value, result.source_as_of, result.unit) == (
        expected, date(2026, 6, 30), "BDT crore cumulative",
    )


def test_june_mei_uses_may_columns_and_dynamic_deficit_page():
    deposits = parse(
        JUNE, table="money_credit", row="B. Deposits of the banking system",
        column="latest_month", unit="BDT crore",
    )
    bank = parse(
        JUNE, table="deficit_financing", row="latest_fy", column="banking system",
        unit="BDT crore cumulative",
    )
    assert (deposits.value, deposits.source_as_of, deposits.unit) == (
        2_041_692.7, date(2026, 5, 31), "BDT crore",
    )
    assert (bank.value, bank.source_as_of, bank.unit) == (
        94_158.9, date(2026, 5, 31), "BDT crore cumulative",
    )


def test_fy_month_end_uses_bangladesh_july_to_june_year():
    assert fy_month_end(2026, 7) == date(2025, 7, 31)
    assert fy_month_end(2026, 6) == date(2026, 6, 30)


def test_duplicate_latest_header_is_ambiguous_and_rejected():
    from parsers.mei_observation import _select_observation

    table = [
        ["(BDT in crore)", None, None],
        ["Particulars", "June, 2026P", "June, 2026P"],
        ["Deposits", "100", "101"],
    ]
    with pytest.raises(ParseError, match="ambiguous"):
        _select_observation(table, selector={
            "table": "money_credit", "row": "Deposits", "column": "latest_month",
            "unit": "BDT crore",
        })


def test_missing_header_cannot_be_replaced_by_report_cover_month():
    from parsers.mei_observation import _select_observation

    table = [["(BDT in crore)"], ["Particulars", "Flow FY26P"], ["Deposits", "123"]]
    with pytest.raises(ParseError, match="header"):
        _select_observation(table, selector={
            "table": "money_credit", "row": "Deposits", "column": "latest_month",
            "unit": "BDT crore",
        })


@pytest.mark.parametrize(
    ("suffix", "status", "fy_end"),
    [("P", "provisional", 2026), ("R", "final", 2026),
     ("P2", "provisional", 2026), ("R1", "final", 2025)],
)
def test_deficit_fiscal_row_suffix_preserves_release_status(suffix, status, fy_end):
    from parsers.mei_observation import _select_observation

    result = _select_observation(
        [["(BDT in crore)", "Particulars", "Banking system"],
         [f"FY{fy_end % 100:02d}{suffix}", "Borrowing", "42"]],
        selector={
            "table": "deficit_financing", "row": "latest_fy",
            "column": "banking system", "unit": "BDT crore cumulative",
        },
    )
    assert (result.value, result.source_as_of, result.unit, result.release_status) == (
        42.0, date(fy_end, 6, 30), "BDT crore cumulative", status,
    )


def test_mei_rejects_unit_found_only_in_neighboring_page_table():
    from parsers.mei_observation import _associated_unit_caption, _select_observation

    table = [
        ["Month", "June, 2026P"],
        ["Deposits", "123"],
    ]
    neighboring_page = (
        "1. Money and credit developments\n"
        "(USD in million)\n"
        "Unrelated table: (BDT in crore)"
    )
    caption = _associated_unit_caption(neighboring_page, "money_credit")
    assert "bdt in crore" not in caption.casefold()
    with pytest.raises(ParseError, match="unit"):
        _select_observation(
            table, selector={
                "table": "money_credit", "row": "Deposits",
                "column": "latest_month", "unit": "BDT crore",
            },
            caption=caption,
        )


@pytest.mark.parametrize(("marker", "expected"), [("FY26P2", "provisional"), ("FY25R1", "final")])
def test_mei_revision_suffix_sets_release_status(marker, expected):
    from parsers.mei_observation import _release_status

    assert _release_status(marker) == expected


# ---------------------------------------------------------------------------
# Deficit financing after BB's August 2026 redesign: the row-label column is
# headed "Period" (was "FY"), and the year-to-date rows are worded differently
# in almost every issue. Both fixtures are page 15 of the real report.
# ---------------------------------------------------------------------------
OCTOBER = ROOT / "tests/_pdfs/bb_mei_2026_october_p15.pdf"
NOVEMBER = ROOT / "tests/_pdfs/bb_mei_2026_november_p15.pdf"


@pytest.mark.parametrize(
    ("path", "period", "column", "expected"),
    [
        (OCTOBER, date(2026, 9, 30), "banking system", 48_035.0),
        (OCTOBER, date(2026, 9, 30), "non-bank", 6_725.0),
        (OCTOBER, date(2026, 9, 30), "Total net domestic financing", 54_760.0),
        (OCTOBER, date(2026, 9, 30), "Net foreign financing", -2_834.0),
        (NOVEMBER, date(2026, 10, 31), "banking system", 60_960.0),
        (NOVEMBER, date(2026, 10, 31), "non-bank", 8_016.0),
        (NOVEMBER, date(2026, 10, 31), "Total net domestic financing", 68_976.0),
        (NOVEMBER, date(2026, 10, 31), "Net foreign financing", -2_971.0),
    ],
)
def test_period_headed_deficit_table_reads_the_newest_year_to_date_row(
    path, period, column, expected,
):
    result = parse(
        path, table="deficit_financing", row="latest_fy", column=column,
        unit="BDT crore cumulative",
    )
    assert (result.value, result.source_as_of, result.unit) == (
        expected, period, "BDT crore cumulative",
    )


def _deficit(*labels: str, heading: str = "Period"):
    """Read a small deficit table whose rows carry the values 1, 2, 3, ..."""
    from parsers.mei_observation import _select_observation

    table = [["(Crore Taka)", None], [heading, "Banking System 1/"]]
    table += [[label, str(value)] for value, label in enumerate(labels, 1)]
    return _select_observation(table, selector={
        "table": "deficit_financing", "row": "latest_fy",
        "column": "banking system", "unit": "BDT crore cumulative",
    })


@pytest.mark.parametrize(
    ("prior", "latest", "period"),
    [  # every wording BB printed between the January and November 2026 issues
        ("July-December of FY 25", "July-December of FY 26", date(2025, 12, 31)),
        ("July-February of FY 25", "July-February of FY 26", date(2026, 2, 28)),
        ("July-May of FY 25", "July-May of FY 26", date(2026, 5, 31)),
        ("July FY26", "July FY27", date(2026, 7, 31)),
        ("July-August, FY26", "July-August, FY27", date(2026, 8, 31)),
        ("July–October, FY26", "July–October, FY27P", date(2026, 10, 31)),
    ],
)
def test_every_year_to_date_wording_bb_uses_is_dated_by_its_own_last_month(
    prior, latest, period,
):
    result = _deficit("FY25", prior, latest)
    assert (result.value, result.source_as_of) == (3.0, period)


@pytest.mark.parametrize("label", [
    "Jul-Oct FY27", "July-Octobr, FY27", "July to October FY27", "FY27 (July-October)",
    "FY27, July-October", "Q1, FY27", "Up to October, FY27", "August, FY27", "FY27*", "",
])
def test_a_figures_row_with_an_unreadable_label_fails_and_never_falls_back(label):
    with pytest.raises(ParseError, match="unreadable MEI deficit row"):
        _deficit("FY 26", label)


def test_the_column_number_row_is_not_mistaken_for_figures():
    assert _deficit("1", "FY 26").source_as_of == date(2026, 6, 30)


@pytest.mark.parametrize("printed", ["-2,971", "−2971", "–2971", "- 2971", "(2,971)"])
def test_a_minus_sign_survives_however_bb_typesets_it(printed):
    from parsers.mei_observation import _numeric

    assert _numeric(printed) == -2_971.0


def test_a_failed_read_says_why_in_the_error():
    with pytest.raises(ParseError, match="unit does not prove"):
        parse(NOVEMBER, table="deficit_financing", row="latest_fy",
              column="banking system", unit="USD million")


@pytest.mark.parametrize(
    ("indicator_id", "value"),
    [  # the first two were printed by BB: July-October FY27, July-December FY25
        ("foreign_borrowing_for_budget_deficit", -2_971.0),
        ("bank_borrowing_for_deficit_financing", -10_001.7),
        # Domestic is the sum of the two, so it can go negative with them.
        ("domestic_borrowing_for_budget_deficit", -2_000.0),
    ],
)
def test_net_repayment_is_inside_the_registry_range(indicator_id, value):
    registry = json.loads((ROOT / "config/sources-v3.json").read_text())
    entry = next(i for i in registry["indicators"] if i["id"] == indicator_id)
    low, high = entry["parse"]["valid_range"]
    assert low <= value <= high
