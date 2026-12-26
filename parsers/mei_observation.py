"""Table-scoped observation extraction for Bangladesh Bank MEI PDFs.

Unlike the legacy line parser, this selects a row and its dated column from
the same extracted table. A cover date alone is never treated as the value's
period.
"""
from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

import pdfplumber

from fetchers.base import FetchResult
from parsers.base import ParseError, ParseResult
from parsers.periods import fy_month_end, parse_fy_end, parse_month_year
from parsers.registry import register

_NUMBER = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?(?![\w.])")
_MONTHS = {name.lower(): number for number, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), 1
)}
_HEADINGS = {
    "money_credit": "money and credit developments",
    "reserve_money": "reserve money developments",
    "deficit_financing": "government deficit financing",
    "imports_lc": "custom-based import",
    "remittance_by_country": "remittance inflow from top ten source countries",
}


# Unit captions as Bangladesh Bank actually prints them. The live MEI
# (October 2026 edition) heads its tables "(Crore Taka)" and
# "(Million USD)"; the "BDT in crore"/"USD in million" forms are kept for
# older editions. Each list stays unit-specific: a crore marker never
# proves USD million, and vice versa.
_CRORE_MARKERS = ("bdt in crore", "crore taka")
_USD_MILLION_MARKERS = ("usd in million", "million usd")


def _norm(value: object) -> str:
    return " ".join(str(value or "").split()).casefold()


def _numeric(value: object) -> float:
    # Net repayment is a real reading, so a minus sign must never be lost to
    # typography: a Unicode minus or en dash, a gap after it, or "(2,971)".
    text = re.sub(r"[−–]", "-", str(value or "").replace("\n", " ")).strip()
    text = re.sub(r"^-\s+", "-", text)
    text = re.sub(r"^\((\d[\d,]*(?:\.\d+)?)\)$", r"-\1", text)
    match = _NUMBER.search(text)
    if not match:
        raise ParseError(f"selected MEI cell has no number: {value!r}")
    return float(match.group().replace(",", ""))


def _release_status(header: str) -> str:
    if re.search(r"(?:\d{4}|\bFY\s*\d{2})P\d*\b", header, re.IGNORECASE):
        return "provisional"
    if re.search(r"(?:\d{4}|\bFY\s*\d{2})R\d*\b", header, re.IGNORECASE):
        return "final"
    return "unknown"


def _header_rows(table: list[list[object]]) -> list[tuple[int, list[object]]]:
    return [
        (index, row) for index, row in enumerate(table)
        if any(
            "particulars" in _norm(cell)
            or _norm(cell) in {"month", "fy"}
            for cell in row
        )
    ]


# A row only the money-and-credit table carries (June, July, Oct 2026
# editions); the reserve-money table never has it.
_TABLE_MARKERS = {"money_credit": "private sector"}

# Rows of the deficit-financing table, as casefolded text. BB rewords the
# year-to-date rows from issue to issue ("July-May of FY 26", "July FY27",
# "July-October, FY27"), so the last month is read from the label itself.
_FULL_FY_ROW = re.compile(r"fy\s*\d{2}(?:[pr]\d*)?")
_YTD_FY_ROW = re.compile(
    r"july(?:\s*[-–]\s*(?P<last>[a-z]+))?(?:\s*,\s*|\s+of\s+|\s+)fy\s*\d{2}(?:[pr]\d*)?"
)

_DATA_CELL = re.compile(r"^\(?[-+]?\d")


def _row_label(row: list[object]) -> str:
    """The row's label text: its leading non-data cells, joined.

    The live money-and-credit table splits a label across cells
    (``['B.', 'Deposits', None, '2079903', ...]``), so matching only
    ``row[0]`` sees just ``'b.'``. Reading stops at the first data cell
    (a number or a ``(+8.51)`` growth figure), so a value is never read
    as label text.
    """
    parts: list[str] = []
    for cell in row:
        text = _norm(cell)
        if _DATA_CELL.match(text):
            break
        if text:
            parts.append(text)
    return " ".join(parts)


def _fiscal_label_period(label: str) -> date | None:
    """Period end of "FY26", "July FY27", "July-October, FY27", or None if unreadable."""
    fy = parse_fy_end(label)
    if fy is None:
        return None
    if _FULL_FY_ROW.fullmatch(label):
        return fy_month_end(fy, 6)
    match = _YTD_FY_ROW.fullmatch(label)
    month = _MONTHS.get(match["last"] or "july") if match else None
    return fy_month_end(fy, month) if month else None


def _deficit_row_period(row: list[object]) -> date | None:
    """The period end of a deficit-financing row, or None if it is not a data row.

    A complete FY row ends 30 June; a year-to-date row ends with its own last
    month. A row that carries figures under a label we cannot read raises:
    skipping it would quietly publish an older row as the latest.
    """
    label = _norm(row[0]) if row else ""
    if _FULL_FY_ROW.fullmatch(label):
        return _fiscal_label_period(label)
    # Captions, notes and the "1 | 2 | 3 | 4 = 2+3" column-number row.
    if label.isdigit() or not any(_DATA_CELL.match(_norm(cell)) for cell in row[1:]):
        return None
    period = _fiscal_label_period(label)
    if period is None:
        raise ParseError(f"unreadable MEI deficit row label {label!r}")
    return period


def _row_index(table: list[list[object]], label: str, *, strategy: str | None = None) -> tuple[int, date | None]:
    needle = _norm(label)
    matches: list[tuple[int, date | None]] = []
    for index, row in enumerate(table):
        first = _norm(row[0]) if row else ""
        if strategy != "latest_fy":
            first = _row_label(row) if row else ""
        next_row = table[index + 1] if index + 1 < len(table) else None
        next_first = _row_label(next_row) if next_row else ""
        joined = f"{first} {next_first}".strip()
        if strategy == "latest_fy":
            period = _deficit_row_period(row)
            if period is None:
                continue
            matches.append((index, period))
        # A label may wrap onto the next row ("B. Deposits of the" /
        # "banking system"), so the joined text can match. But a needle that
        # sits wholly in the NEXT row belongs to that row, not this one
        # ("banks" + "B. Deposits of the" must not match "B. Deposits").
        elif first and (
            needle in first or (needle in joined and needle not in next_first)
        ):
            matches.append((index, None))
    if not matches:
        raise ParseError(f"MEI row {label!r} not found")
    if strategy == "latest_fy":
        newest = max(period for _, period in matches if period)
        latest = [(index, period) for index, period in matches if period == newest]
        if len(latest) != 1:
            raise ParseError(f"ambiguous latest MEI fiscal row for {label!r}")
        return latest[0]
    if len(matches) != 1:
        raise ParseError(f"ambiguous MEI row {label!r}")
    return matches[0]


def _associated_unit_caption(page_text: str, table_kind: str) -> str:
    """Return only the unit caption immediately associated with this MEI section."""
    lines = page_text.splitlines()
    heading = _HEADINGS[table_kind]
    for index, line in enumerate(lines):
        if heading not in _norm(line):
            continue
        caption_lines: list[str] = []
        for candidate in lines[index + 1:index + 4]:
            normalized = _norm(candidate)
            if re.match(r"\d+\.\s", normalized):
                break
            if any(marker in normalized for marker in (*_CRORE_MARKERS, *_USD_MILLION_MARKERS)):
                caption_lines.append(candidate)
                break
            if normalized:
                break
        return " ".join(caption_lines)
    return ""


def _unit_in_table(table: list[list[object]], unit: str, caption: str = "") -> bool:
    text = _norm(" ".join(str(cell or "") for row in table for cell in row) + " " + caption)
    if unit == "BDT crore cumulative":
        unit = "BDT crore"
    if unit == "ratio":
        # The ratio row is dimensionless even though the same reserve-money
        # table's balances are headed BDT crore.
        return "money multiplier" in text
    if unit == "BDT crore":
        return any(marker in text for marker in _CRORE_MARKERS)
    if unit == "USD million":
        return any(marker in text for marker in _USD_MILLION_MARKERS)
    return False


def _select_month_column(table: list[list[object]]) -> tuple[int, date, str]:
    candidates: list[tuple[int, date, str]] = []
    for _, row in _header_rows(table):
        for column, cell in enumerate(row):
            date_end = parse_month_year(str(cell or ""))
            if date_end is not None:
                candidates.append((column, date_end, str(cell)))
    if not candidates:
        raise ParseError("MEI table is missing a dated month header")
    latest_date = max(item[1] for item in candidates)
    latest = [item for item in candidates if item[1] == latest_date]
    if len(latest) != 1:
        raise ParseError(f"ambiguous MEI date header for {latest_date.isoformat()}")
    return latest[0]


def _select_country_remittance(table: list[list[object]], *, country: str) -> ParseResult:
    """One country's fiscal-year-to-date remittance, in USD billion.

    The table is two side-by-side halves (Country | Million USD | Share), one per
    fiscal year. BB printed the current year on the left up to July 2026 and on
    the right since, so the half is chosen by its own dated heading. A half whose
    heading we cannot read raises: skipping it could publish last year's figure.
    """
    head = next((
        index for index, row in enumerate(table)
        if index > 0 and any(_norm(cell) == "country" for cell in row)
    ), None)
    if head is None:
        raise ParseError("MEI remittance table is missing its Country header")
    halves: list[tuple[date, int, str]] = []
    for column, cell in enumerate(table[head]):
        if _norm(cell) != "country":
            continue
        heading = str(table[head - 1][column] or "") if column < len(table[head - 1]) else ""
        period = _fiscal_label_period(_norm(heading))
        if period is None:
            raise ParseError(f"unreadable MEI remittance period {heading!r}")
        amount_head = _norm(table[head][column + 1]) if column + 1 < len(table[head]) else ""
        if not any(marker in amount_head for marker in _USD_MILLION_MARKERS):
            raise ParseError(f"MEI remittance amount is not in million USD: {amount_head!r}")
        halves.append((period, column, heading))
    # Same months, one fiscal year apart: a misprinted heading must not make
    # last year's half look like the newer one.
    halves.sort()
    periods = [half[0] for half in halves]
    if len(periods) != 2 or (periods[1].year - periods[0].year, periods[0].month) != (1, periods[1].month):
        raise ParseError(f"MEI remittance halves are not one year apart: {[h[2] for h in halves]}")
    period, column, heading = halves[1]
    rows = [
        row for row in table[head + 1:]
        if column + 1 < len(row) and _norm(row[column]) == _norm(country)
    ]
    if len(rows) != 1:
        raise ParseError(f"{len(rows)} MEI remittance rows for {country!r} in {heading!r}")
    amount = _norm(rows[0][column + 1])
    if not _NUMBER.fullmatch(amount):
        raise ParseError(f"MEI remittance amount is not one number: {amount!r}")
    return ParseResult(
        value=_numeric(amount) / 1000, _parse_strategy="mei_observation",
        source_as_of=period, unit="USD billion", release_status=_release_status(heading),
    )


def _select_observation(
    table: list[list[object]], *, selector: dict[str, Any], caption: str = "",
) -> ParseResult:
    """Select a value and its unit/release marker/period from one table."""
    row_selector = str(selector.get("row", ""))
    column_selector = str(selector.get("column", ""))
    unit = str(selector.get("unit", ""))
    if selector.get("table") == "remittance_by_country":
        if (column_selector, unit) != ("latest_fytd", "USD billion"):
            raise ParseError(f"unsupported MEI remittance selector {selector!r}")
        return _select_country_remittance(table, country=row_selector)
    if not _unit_in_table(table, unit, caption):
        raise ParseError(f"MEI table unit does not prove {unit!r}")

    if column_selector == "latest_month":
        column, period, header = _select_month_column(table)
        row_index, _ = _row_index(table, row_selector)
    elif column_selector in {"latest_fy", "banking system", "non-bank", "Total net domestic financing", "Net foreign financing"}:
        row_index, period = _row_index(
            table, row_selector or "FY", strategy="latest_fy",
        )
        # The label column is headed "FY" up to the July 2026 issue and
        # "Period" since August 2026.
        head_row = next((
            row for row in table
            if any("particulars" in _norm(c) for c in row)
            or (row and _norm(row[0]) in {"fy", "period"})
        ), None)
        if head_row is None:
            raise ParseError("MEI deficit table is missing its column header")
        if column_selector == "latest_fy":
            raise ParseError("MEI fiscal selector requires a named financing column")
        matches = [
            i for i, cell in enumerate(head_row)
            if column_selector.casefold() in _norm(cell)
        ]
        if len(matches) != 1:
            raise ParseError(f"ambiguous or missing MEI column {column_selector!r}")
        column = matches[0]
        header = str(head_row[column] or "")
    elif column_selector in {"Import LCs opening", "Import LCs settlement"}:
        period, row_index, column, header = _latest_lc_selection(table, column_selector)
    else:
        raise ParseError(f"unsupported MEI column selector {column_selector!r}")

    # Table identity, checked last so header/row errors stay specific. The
    # short "B. Deposits" selector is also a prefix of reserve money's
    # "B. Deposits Held with BB*", so a money-and-credit read must prove it is
    # on the money-and-credit table rather than rely on page layout.
    marker = _TABLE_MARKERS.get(str(selector.get("table", "")))
    if marker and marker not in _norm(" ".join(str(c or "") for r in table for c in r)):
        raise ParseError(f"MEI table is not {selector.get('table')!r} (no {marker!r})")

    try:
        raw = table[row_index][column]
    except (IndexError, TypeError) as exc:
        raise ParseError("MEI selected row/column is outside the table") from exc
    row_context = str(table[row_index][0] or "") if table[row_index] else ""
    status = _release_status(f"{header} {row_context}")
    return ParseResult(
        value=_numeric(raw), _parse_strategy="mei_observation", source_as_of=period,
        unit=unit, release_status=status,
    )


def _latest_lc_selection(table: list[list[object]], column_name: str) -> tuple[date, int, int, str]:
    top_rows = [row for row in table[:4] if row]
    column_header_candidates = [
        i for row in top_rows for i, cell in enumerate(row)
        if _norm(cell) == _norm(column_name)
    ]
    columns = sorted(set(column_header_candidates))
    if len(columns) != 1:
        raise ParseError(f"ambiguous or missing MEI LC column {column_name!r}")
    column = columns[0]
    target_year: int | None = None
    target_header = ""
    for row in table[:8]:
        if row and _norm(row[0]) == "month" and column < len(row):
            fy = parse_fy_end(str(row[column] or ""))
            if fy is not None and (target_year is None or fy > target_year):
                target_year = fy
                target_header = str(row[column])
    if target_year is None:
        raise ParseError("MEI LC table is missing a fiscal-year column header")
    month_rows: list[tuple[int, int]] = []
    for row_index, row in enumerate(table):
        label = _norm(row[0]) if row else ""
        month = _MONTHS.get(label)
        if month:
            month_rows.append((row_index, month))
    if not month_rows:
        raise ParseError("MEI LC table is missing monthly rows")
    row_index, month = max(month_rows, key=lambda item: (item[1] - 7) % 12)
    period = fy_month_end(target_year, month)
    return period, row_index, column, target_header


def _instruction(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value)
    except (ValueError, TypeError) as exc:
        raise ParseError("MEI observation instruction must be JSON") from exc
    if not isinstance(parsed, dict) or not {"table", "row", "column", "unit"} <= parsed.keys():
        raise ParseError("MEI observation instruction needs table, row, column and unit")
    return parsed


@register("mei_observation")
class MeiObservationParser:
    def parse(self, artifact: FetchResult, instruction: str) -> ParseResult:
        selector = _instruction(instruction)
        heading = _HEADINGS.get(str(selector["table"]))
        if heading is None:
            raise ParseError(f"unknown MEI table selector {selector['table']!r}")
        matches: list[ParseResult] = []
        rejected: list[str] = []
        with pdfplumber.open(artifact.artifact_path) as pdf:
            for page in pdf.pages:
                page_text = _norm(page.extract_text() or "")
                if heading not in page_text:
                    continue
                for table in page.extract_tables():
                    try:
                        result = _select_observation(
                            table, selector=selector,
                            caption=_associated_unit_caption(
                                page.extract_text() or "", str(selector["table"]),
                            ),
                        )
                    except ParseError as exc:
                        rejected.append(str(exc))
                        continue
                    matches.append(result)
        if not matches:
            why = "; ".join(dict.fromkeys(rejected)) or "no table under that heading"
            raise ParseError(f"no MEI table matched selector {selector!r}: {why}")
        if len(matches) != 1:
            raise ParseError(f"ambiguous MEI table for selector {selector!r}")
        result = matches[0]
        if (
            selector["table"] == "remittance_by_country"
            and result.source_as_of > artifact.fetched_at.date()
        ):
            raise ParseError(f"MEI remittance period {result.source_as_of} is after the fetch")
        return result
