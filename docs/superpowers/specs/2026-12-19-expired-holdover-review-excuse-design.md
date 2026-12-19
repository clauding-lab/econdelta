# Expired hold-overs must not take down the night's run

**Date:** 19 December 2026 (BDT). **Owner approval:** design approved in session, 19 Dec ~22:30 BDT.
**Size:** small change. One PR, `aggregate_latest.py` + `utils/opus_review.py` + tests + docs.

## Why

When a source fails, `_build_v3_blocks` republishes its last good reading for at most 60 days
(`_load_last_good_snapshot(max_days_back=60)`). On day 61 the indicator is skipped and its key
vanishes from the bundle. The Opus reviewer compares today against the last five archived
bundles, where the key still exists, and its first instruction is to report missing data. A
flagged id that is absent from today's data cannot be quarantined (there is nothing to swap),
so `quarantine_observations` returns a hard reject: the run exits 1 and yesterday's
`latest.json` is kept.

Evidence:

- 30 Aug 2026: landmine 58 records this chain for `treasury_bill_outstanding`.
- 20 Dec 2026 02:55 BDT: `food_oil_soybean`, `food_lentil_moong` and `debt_gdp_ratio` pass day 60
  together (last good reading scraped 19 Oct, 20:41–20:49 UTC, read on ExonVPS).
- That a missing id hard-rejects the run is shown by the box log of 19 Nov 2026
  (`missing=['call_money_rate_14d']`, both runs rejected). **That night is a different cause**
  (an optional tenor of a live indicator, see "Known gaps") and this change does not fix it.
  On 19 Dec the reviewer saw the same absence and passed it, so a missing id's outcome depends
  on the reviewer's mood.

The 7-day alarm landmine 58 added makes the hold-over loud. Nothing yet handles the day it ends.

*Corrected after adversarial review, 19 Dec: the first draft cited 19 Nov as the same situation.*

## Goal

A figure the pipeline itself withheld, because today's parse failed and no good reading exists
inside the 60-day window, cannot by its absence alone hard-reject the run.

## Non-goals

- Retiring the dead indicators from `config/sources-v3.json` (owner decision, separate).
- What The Brief does on a night EconDelta rejects.
- The wider rule that any other missing id is a hard reject. That stays exactly as it is.
- Changing the 60-day window or the 7-day alarm.

## Anti-goals

- The excuse must never put a value into the bundle. It can only decline to treat a known,
  deliberate gap as a failure.
- The reviewer must not be told to hide anything (landmine 57: do not ask a model to suppress
  a report to prevent a downstream reaction). It is told what the pipeline did and that its
  report is re-checked in code.
- No excuse without the run's own evidence (landmine 57: a guard that excuses data needs its
  own evidence).

## Approaches considered

- **A. Excuse list in code (chosen), with B as a helper.** The run records which ids it
  withheld; on a reject, flagged ids on that record and truly absent from today's data are
  removed before the hard-reject decision. Mirrors `_drop_expected_fy_resets` (landmine 56/57).
- **B. Prompt only.** Tell the reviewer the ids expired. Not reliable alone: the reviewer gave
  opposite verdicts on 19 Nov and 19 Dec.
- **C. Strip expired ids from the history shown to the reviewer.** Deterministic, but it blinds
  the reviewer to an indicator disappearing.
- Retiring the ids from the registry does not help: they stay in the five-day history, and the
  next dead source repeats the problem.

## Design

1. **Record.** At the skip site in `_build_v3_blocks` (today's snapshot bad, and
   `_load_last_good_snapshot` returns `None`), append
   `Alert(indicator_id=…, type="stale_fallback_expired", severity="error")` only if
   `_fallback_provably_expired`: the newest good snapshot is readable, dated, and older than the
   window. Never-parsed, unreadable and undated cases get no record (review finding: a day-one
   failure must not be excused). The other skip (`_load_v3_snapshot` is `None`: folder missing
   or empty, or newest file corrupt) also gets none and stays a hard reject if flagged.
2. **Names.** `_expired_fallback_names(alerts)` returns every name an expired id is published
   under: the registry id plus its `BRIEF_ALIASES` / `BRIEF_CONVERSIONS` children (the reviewer
   sees the post-alias bundle, landmine 57).
3. **Excuse.** `_drop_expired_fallbacks(flagged, data, observations, expired_names)` removes a
   flagged id only when it is in `expired_names` AND absent from `data` AND absent from
   `observations` AND its parent id is absent from `data`. Returns
   `(still_flagged, excused, evidence)`. Anything else is untouched, including the empty-string
   id the decoder uses for an unmappable reject.
4. **Wiring in `main()`.** Runs after the fiscal-year override. If every flagged id was excused
   (by either override), publish today's data unchanged and notify. Otherwise quarantine the
   rest as today.
5. **Breadth (controller's call, flagged for the owner).** The withheld override runs before
   the raw flagged count is taken, so ids excused as expired do not count toward
   `MAX_QUARANTINE_FIELDS`. Breadth measures how much of today's *data* the reviewer
   distrusts; an id the pipeline withheld is not today's data, and the reviewer flagging it is
   an accurate observation. Without this, three expired ids plus the three or four fields the
   reviewer has flagged most nights in December would exceed five and hard-reject anyway.
   Fiscal-year excusals keep their existing breadth rule.
6. **Prompt.** `review_data(expired_ids=…)` adds a block naming the ids, saying the pipeline
   withheld them on purpose, that their absence alone is not publication-blocking, and that any
   id listed is re-checked downstream against the pipeline's own record.
7. **Say so.** `_notify_newly_expired` sends one Discord message, deduped per day, when an
   expired id is still present in the previous accepted `latest.json` (the night it drops out).
   Every excusal is logged and notified with the ids and the evidence.

## Tests (written first)

- Day 60 publishes the held value with no `stale_fallback_expired` alert; day 61 withholds the
  key and raises exactly one.
- The excuse: expired and absent is excused; expired but present is not; missing but not
  expired is not; alias child of an expired parent is; the empty id is not.
- `main()`: a reject naming only an expired id publishes (exit 0) and notifies; a reject naming
  an expired id plus an unrecorded missing id still hard-rejects (exit 1, `latest.json`
  untouched); a reject naming an expired id plus a real anomaly quarantines the anomaly and
  publishes; expired ids do not count toward breadth.
- The prompt names the expired ids and does not tell the reviewer to omit them.
- The newly-expired message fires once per day and only for ids in the previous bundle.

## Left to the builder

Exact wording of log lines and Discord messages. A new numbered AGENTS.md landmine and an
`AGENT_LEARNINGS.md` entry go in the same PR.

## Known gaps, not fixed here

Only alias and unit-conversion children of an expired registry id are mapped. These vanished
keys still hard-reject if the reviewer names them:

- keys fanned out of a dict-valued indicator (`call_money_rate_*`, `dommr`/`bofr`,
  `dse_sector_*`, `npl_*_pct`, `deposits_*_cr`);
- derived keys (`crr_utilisation_pct`, `slr_utilisation_pct`, `nbr_fytd_cross_check`);
- an optional sub-key of a live parent, e.g. `call_money_rate_14d` on a day BB lists no 14-day
  deal. This is the 19 Nov 2026 reject. It needs its own owner decision.

A fully excused reject publishes even if the reviewer's free-text reason also objects to a
value it did not name. The fiscal-year override has the same exposure; the alert says so.
