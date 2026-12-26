# Stored rows dated too late, 26 December 2026

**Status: for approval. Nothing has been changed.** Apply only after the date fix has run cleanly for five nights. Until then the last five saved snapshots can still hold the old date, and a review rejection could write it back.

For imports and liquidity the numbers are right and only the dates are wrong. The reserve ratio also has 20 rows that mix two months. Each month below is printed on Bangladesh Bank's own table and was read from ten issues, January to November 2026.

## Import categories total (`categorywise_fy_import_breakdown`, USD billion)

| Value | Covers | Stored under | Belongs under |
|---|---|---|---|
| 54.55328 | July-March FY26 | 30 Apr 2026 | 31 Mar 2026 |
| 61.62 | July-April FY26 | 31 May 2026 | 30 Apr 2026 |
| 67.7276 | July-May FY26 | 30 Jun 2026 | 31 May 2026 |
| 75.24 | Full year FY26 | 31 Jul 2026 | 30 Jun 2026 |
| 6.78199 | July FY27 | 31 Aug 2026 | 31 Jul 2026 |
| 12.896 | July-August FY27 | 30 Sep 2026 | 31 Aug 2026 |
| 20.427 | July-September FY27 | 31 Oct 2026 | 30 Sep 2026 |
| 27.245 | July-October FY27 | 30 Nov 2026 | 31 Oct 2026 |

After the move, 30 Nov 2026 holds no row until Bangladesh Bank publishes July-November.

## Excess liquidity (`excess_liquid_asset_total_minimum` and its copy `banking_excess_liquid`, Tk crore)

| Value | Covers | Stored under | Belongs under |
|---|---|---|---|
| 423,095.28 | End July 2026 | 31 Aug 2026 | 31 Jul 2026 |
| 441,954 | End August 2026 | 30 Sep and 31 Oct 2026 | 31 Aug 2026 |
| 480,442 | End October 2026 | 30 Nov 2026 | 31 Oct 2026 |

After the move, 30 Sep and 30 Nov 2026 hold no row. Bangladesh Bank never printed an end-September figure in these issues. Each name has only these four rows in the database; none is stored before 31 Aug 2026.

## Reserve ratio (`slr_utilisation_pct`, %)

This is excess liquidity divided by deposits. Until 20 October it was worked out without checking that both were for the same month, and stored under the day it ran.

| Value | Rows stored under | What it really is | Action |
|---|---|---|---|
| 19.9305 | 25 and 26 Sep 2026 (2 rows) | End June, both parts | One row under 30 Jun 2026 |
| 19.8348 | 27 Sep to 18 Oct 2026 (20 rows) | July liquidity over August deposits | Remove; no end-July deposits were printed in these issues |
| 20.7189 | 19 Oct 2026 (1 row) | End August, both parts | Move to 31 Aug 2026 |

## Notes

- The first nightly run with the fix writes both 31 Oct 2026 values itself. The rows under 30 Nov stay until they are removed by an approved repair, and look newer until then.
- `slr_utilisation_pct` has not been published since 19 October, because its two inputs carried different dates. The fix gives 22.1387% for end October. It appears only when Bangladesh Bank prints both tables for the same month.
- Older daily rows from May and early June are capture-day copies and are not listed.
