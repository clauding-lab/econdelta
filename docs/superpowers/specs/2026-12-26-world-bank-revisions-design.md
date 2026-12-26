# Noticing World Bank price revisions (report only)

**Date:** 26 December 2026 (BST). **Owner approval:** design approved in session, 26 December.
**Size:** small. One PR.

## Why

The World Bank corrects old months of its Pink Sheet. We save only the newest month, so ours go
out of date. Compared on 26 December 2026 with the file updated 2 December:

| Price | Months compared (before November) | Changed | Largest change |
|---|---|---|---|
| LNG | 6 | 6 | 17.4% |
| Palm oil | 6 | 4 (one more is rounding) | 3.4% |
| Wheat | 6 | 0 | rounding |

## What it does

After the nightly save, compare the newest 12 months in the file already downloaded with the rows
we hold, and report the differences to a log and Discord. **It has no code that writes a price.**

- **Rounding:** differences up to 0.1% are ignored.
- **Size limit:** LNG 25%, palm oil and wheat 10%. Above it, the month is reported as "too large". A month we hold
  whose cell is now blank is reported too; a whole row or column that disappears is not.
- **Misread stops:** (a) every price has changed in more than half its months: the rows have
  probably slipped, so the whole file is held; (b) one price has 3 or more changes in the same
  direction, each at least 1% and within 1 point of each other: probably a unit change, so that
  price is held. A price needs 3 comparable months to be judged, and (a) needs 2 such prices.
- **Protected rows:** a row whose source is not "World Bank Pink Sheet" is never proposed. It still
  counts as evidence for the misread stops.
- **Existing months only:** a month we do not hold is not filled. Nothing is deleted.
- **Said once:** the same finding is not repeated every night, unless Discord did not take it.
- **Never breaks the nightly save:** an error here is a warning; the exit code does not change. The extra
  database read may take 10 seconds to connect and 10 to answer, because the whole job is stopped
  at 120.

**Changed from the design as shown:** it said "stop if most months move together". All six LNG
months moved for real, by different amounts, so a plain "most months" rule would block genuine
corrections. (a) and (b) are the patterns that point to a misread.

## Approaches

1. **Compare and report, then decide on saving (chosen).**
2. Save all history every night: simplest, but one bad file could damage years of rows.
3. Repair by hand: safe, but the list keeps growing.

## Not included

Saving corrections (separate approval; switching it on would apply 10 of the 40 rows waiting in the
26 December repair list), filling January to May 2026, and Bangladesh Bank figures.
The Discord message has no room for a fourth price or a longer window; split it before adding one.

## Plan

1. `parse_recent_months(workbook_bytes, months=12) -> dict[str, dict[date, float]]` in
   `scrapers/world_bank_pink_sheet.py`, sharing the header lookup with `parse_pink_sheet`.
2. `find_revisions(stored, official, limits, source) -> list[Finding]` in `utils/revisions.py`, pure.
3. `report_revisions(findings, log_path, name)` in the same file: log and Discord.
4. Call from `main()` after a successful save, contained.

Tests use a trimmed copy of the real 2 December file and the values we really held.
