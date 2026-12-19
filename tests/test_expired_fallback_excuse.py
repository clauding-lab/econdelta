"""A figure the pipeline withheld on purpose must not take down the night.

When a source fails, `_build_v3_blocks` republishes its last good reading for
at most 60 days. On day 61 the indicator is skipped and its key vanishes from
the bundle. The Opus reviewer compares today against the last five archived
bundles, where the key still exists, and is told to report missing data. A
flagged id that is absent from today's data cannot be quarantined, so the run
hard-rejects and yesterday's `latest.json` is kept.

That is the chain landmine 58 recorded for `treasury_bill_outstanding`
(30 Aug 2026). On 20 Dec 2026 three dead-source indicators (`food_oil_soybean`,
`food_lentil_moong`, `debt_gdp_ratio`) pass day 60 on the same night.

A missing key that the run did NOT withhold is a different failure and is out
of scope: e.g. `call_money_rate_14d`, which is absent any day BB lists no
14-day deal while its parent indicator is live, hard-rejected both runs on
19 Nov 2026 and still would. These tests pin that it still does.

These tests pin the rule: an id the run itself recorded as withheld (today's
parse failed AND no good reading inside the window) is excused when the
reviewer flags its absence. Nothing else is. The excuse never writes a value.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

import aggregate_latest as agg
from utils.schema import Alert

EXPIRED = "food_oil_soybean"
HEALTHY = "general_inflation"
NOW = datetime(2026, 12, 19, 20, 55, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _no_database(monkeypatch):
    monkeypatch.setenv("ECONDELTA_SKIP_SUPABASE", "1")


def _expired_alert(indicator_id: str = EXPIRED) -> Alert:
    return Alert(indicator_id=indicator_id, type="stale_fallback_expired", severity="error")


def _price_snapshot(day: datetime, value: float, *, bad: bool = False) -> dict:
    return {
        "indicator_id": EXPIRED,
        "domain": "food",
        "cadence": "daily",
        "scraped_at": day.isoformat(),
        "source_url": "http://market.dam.gov.bd/market_daily_price_report",
        "value": value,
        "value_type": "price_bdt",
        "_provenance": "needs_review" if bad else "deterministic",
        "_parse_strategy": "extract_failed" if bad else "dam_ticker",
    }


def _write_expired_history(data_dir: Path, *, now: datetime, good_age_days: int | None) -> None:
    """A bad snapshot for today and, optionally, one good one `good_age_days` back."""
    d = data_dir / EXPIRED
    d.mkdir(parents=True, exist_ok=True)
    if good_age_days is not None:
        good_day = now - timedelta(days=good_age_days)
        (d / f"{good_day:%Y-%m-%d}.json").write_text(json.dumps(_price_snapshot(good_day, 164.0)))
    (d / f"{now:%Y-%m-%d}.json").write_text(json.dumps(_price_snapshot(now, 0.0, bad=True)))


class TestTheRunRecordsWhatItWithheld:
    def _build(self, tmp_path, monkeypatch, *, good_age_days: int | None):
        data_dir = tmp_path / "data"
        _write_expired_history(data_dir, now=NOW, good_age_days=good_age_days)
        reg = tmp_path / "sources-v3.json"
        reg.write_text(json.dumps(
            {"indicators": [{"id": EXPIRED, "domain": "food", "cadence": "daily"}]}
        ))
        monkeypatch.setattr(agg, "SOURCES_V3_PATH", reg)
        monkeypatch.setattr(agg, "DATA_DIR", data_dir)
        data, _domains, _freshness, alerts = agg._build_v3_blocks(NOW)
        return data, alerts

    def test_day_60_still_publishes_the_held_figure(self, tmp_path, monkeypatch):
        data, alerts = self._build(tmp_path, monkeypatch, good_age_days=60)
        assert data[EXPIRED] == 164.0
        assert [a for a in alerts if a.type == "stale_fallback_expired"] == []

    def test_day_61_withholds_the_key_and_says_so(self, tmp_path, monkeypatch):
        """The 20 Dec 2026 shape: last good reading 61 days back."""
        data, alerts = self._build(tmp_path, monkeypatch, good_age_days=61)
        assert EXPIRED not in data
        expired = [a for a in alerts if a.type == "stale_fallback_expired"]
        assert [a.indicator_id for a in expired] == [EXPIRED]
        assert expired[0].severity == "error"

    def test_a_source_that_never_parsed_gets_no_record(self, tmp_path, monkeypatch):
        """No good reading ever is not "a hold-over that ran out". It cannot be
        in the reviewer's history either, so it needs no excuse."""
        data, alerts = self._build(tmp_path, monkeypatch, good_age_days=None)
        assert EXPIRED not in data
        assert [a for a in alerts if a.type == "stale_fallback_expired"] == []

    def test_an_undated_good_reading_from_yesterday_is_not_an_expiry(self, tmp_path, monkeypatch):
        """Day ONE of a failure must never be excused. If yesterday's good
        snapshot has no usable `scraped_at`, the lookback gives up — but that
        is "cannot tell", not "ran out"."""
        data_dir = tmp_path / "data"
        _write_expired_history(data_dir, now=NOW, good_age_days=None)
        yesterday = NOW - timedelta(days=1)
        good = _price_snapshot(yesterday, 164.0)
        del good["scraped_at"]
        (data_dir / EXPIRED / f"{yesterday:%Y-%m-%d}.json").write_text(json.dumps(good))
        _data, alerts = self._build_existing(tmp_path, monkeypatch, data_dir)
        assert [a for a in alerts if a.type == "stale_fallback_expired"] == []

    def test_an_unreadable_newer_snapshot_is_not_an_expiry(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        _write_expired_history(data_dir, now=NOW, good_age_days=61)
        yesterday = NOW - timedelta(days=1)
        (data_dir / EXPIRED / f"{yesterday:%Y-%m-%d}.json").write_text("{ truncated")
        _data, alerts = self._build_existing(tmp_path, monkeypatch, data_dir)
        assert [a for a in alerts if a.type == "stale_fallback_expired"] == []

    def test_an_indicator_with_no_snapshot_at_all_gets_no_record(self, tmp_path, monkeypatch):
        """The OTHER skip in `_build_v3_blocks` (`_load_v3_snapshot` is None:
        the folder is missing or empty, or the newest file is corrupt) is a
        new failure. It raises nothing, so it stays a hard reject if flagged."""
        data_dir = tmp_path / "data"
        (data_dir / EXPIRED).mkdir(parents=True)
        data, alerts = self._build_existing(tmp_path, monkeypatch, data_dir)
        assert EXPIRED not in data
        assert alerts == []

    def _build_existing(self, tmp_path, monkeypatch, data_dir):
        reg = tmp_path / "sources-v3.json"
        reg.write_text(json.dumps(
            {"indicators": [{"id": EXPIRED, "domain": "food", "cadence": "daily"}]}
        ))
        monkeypatch.setattr(agg, "SOURCES_V3_PATH", reg)
        monkeypatch.setattr(agg, "DATA_DIR", data_dir)
        data, _domains, _freshness, alerts = agg._build_v3_blocks(NOW)
        return data, alerts

    def test_the_expiry_boundary_matches_the_lookback_exactly(self, tmp_path, monkeypatch):
        """Day 60 is still inside the window, day 61 is out — the same edge
        `_load_last_good_snapshot` uses, so the two can never disagree."""
        for age, expected in ((60, False), (61, True)):
            data_dir = tmp_path / f"data{age}"
            _write_expired_history(data_dir, now=NOW, good_age_days=age)
            monkeypatch.setattr(agg, "DATA_DIR", data_dir)
            assert agg._fallback_provably_expired(EXPIRED, today=NOW.date()) is expected
            assert (agg._load_last_good_snapshot(EXPIRED, today=NOW.date()) is None) is expected

    def test_the_record_and_the_lookback_share_one_window(self):
        """Two literals describing one quantity drift apart (landmine 58)."""
        import inspect

        sig = inspect.signature(agg._load_last_good_snapshot)
        assert sig.parameters["max_days_back"].default == agg.STALE_FALLBACK_MAX_DAYS
        sig = inspect.signature(agg._fallback_provably_expired)
        assert sig.parameters["max_days_back"].default == agg.STALE_FALLBACK_MAX_DAYS

    def test_the_seven_day_alarm_does_not_pick_up_the_new_record(self, tmp_path, monkeypatch):
        """`_notify_long_stale_fallbacks` describes a figure being republished.
        An expired id republishes nothing, so that message must not name it."""
        sent: list[tuple] = []
        monkeypatch.setattr(agg, "notify", lambda *a, **k: sent.append(a) or True)
        monkeypatch.setattr(agg, "STALE_FALLBACK_ALERT_STATE_PATH", tmp_path / "state.json")
        assert agg._notify_long_stale_fallbacks([_expired_alert()]) is False
        assert sent == []


class TestExpiredNames:
    def test_only_the_expiry_record_counts(self):
        alerts = [
            _expired_alert("debt_gdp_ratio"),
            Alert(indicator_id="tax_revenue", type="stale_fallback", severity="error", age_days=9),
        ]
        assert agg._expired_fallback_names(alerts) == {"debt_gdp_ratio": "debt_gdp_ratio"}

    def test_the_20_dec_food_prices_vanish_under_three_names_each(self):
        """Why alias inheritance is not optional: each food price is also
        published as a `_bdt` key and a `dam_` key, so one dead source removes
        three names from the bundle the reviewer compares."""
        names = agg._expired_fallback_names([_expired_alert("food_oil_soybean")])
        assert set(names) == {"food_oil_soybean", "food_oil_soybean_bdt", "dam_oil"}
        assert set(names.values()) == {"food_oil_soybean"}

    def test_alias_and_conversion_children_inherit_the_record(self):
        """The reviewer sees the post-alias bundle and flags whichever name it
        noticed (landmine 57), so the children must be excusable too."""
        names = agg._expired_fallback_names([_expired_alert("tax_revenue")])
        assert names["tax_revenue"] == "tax_revenue"
        assert names["nbr_fytd_collected_cr"] == "tax_revenue"
        assert names["fiscal_nbr_collected_trn"] == "tax_revenue"


class TestDropExpiredFallbacks:
    NAMES = {EXPIRED: EXPIRED}

    def test_an_expired_id_absent_from_today_is_excused(self):
        still, excused, evidence = agg._drop_expired_fallbacks(
            [EXPIRED], {HEALTHY: 8.0}, {}, self.NAMES
        )
        assert still == []
        assert excused == [EXPIRED]
        assert len(evidence) == 1 and EXPIRED in evidence[0]

    def test_a_missing_id_the_run_did_not_withhold_is_not_excused(self):
        """Any other vanished field is still the whole-run hard reject it was."""
        still, excused, _ = agg._drop_expired_fallbacks(
            ["call_money_rate_14d"], {HEALTHY: 8.0}, {}, self.NAMES
        )
        assert still == ["call_money_rate_14d"]
        assert excused == []

    def test_an_id_that_is_present_today_is_never_excused(self):
        """If the key is in today's data the reviewer is objecting to a VALUE,
        and a withheld-record must not wave a value through."""
        still, excused, _ = agg._drop_expired_fallbacks(
            [EXPIRED], {EXPIRED: 164.0}, {}, self.NAMES
        )
        assert still == [EXPIRED]
        assert excused == []

    def test_an_id_with_a_live_observation_is_never_excused(self):
        still, excused, _ = agg._drop_expired_fallbacks(
            [EXPIRED], {}, {EXPIRED: object()}, self.NAMES
        )
        assert still == [EXPIRED]
        assert excused == []

    def test_an_alias_child_is_not_excused_while_its_parent_has_an_observation(self):
        names = {"tax_revenue": "tax_revenue", "nbr_fytd_collected_cr": "tax_revenue"}
        still, excused, _ = agg._drop_expired_fallbacks(
            ["nbr_fytd_collected_cr"], {}, {"tax_revenue": object()}, names
        )
        assert (still, excused) == (["nbr_fytd_collected_cr"], [])

    def test_an_alias_child_is_excused_only_while_its_parent_is_absent(self):
        names = {"tax_revenue": "tax_revenue", "nbr_fytd_collected_cr": "tax_revenue"}
        still, excused, _ = agg._drop_expired_fallbacks(["nbr_fytd_collected_cr"], {}, {}, names)
        assert (still, excused) == ([], ["nbr_fytd_collected_cr"])
        still, excused, _ = agg._drop_expired_fallbacks(
            ["nbr_fytd_collected_cr"], {"tax_revenue": 1.0}, {}, names
        )
        assert (still, excused) == (["nbr_fytd_collected_cr"], [])

    def test_an_alias_child_that_is_present_is_never_excused(self):
        """The child name is in today's bundle (fed from somewhere) while the
        parent is gone: the reviewer is objecting to a value."""
        names = {"tax_revenue": "tax_revenue", "nbr_fytd_collected_cr": "tax_revenue"}
        still, excused, _ = agg._drop_expired_fallbacks(
            ["nbr_fytd_collected_cr"], {"nbr_fytd_collected_cr": 1.0}, {}, names
        )
        assert (still, excused) == (["nbr_fytd_collected_cr"], [])
        still, excused, _ = agg._drop_expired_fallbacks(
            ["nbr_fytd_collected_cr"], {}, {"nbr_fytd_collected_cr": object()}, names
        )
        assert (still, excused) == (["nbr_fytd_collected_cr"], [])

    def test_the_unmappable_reject_marker_is_left_alone(self):
        """The decoder turns a malformed reject into `missing=[""]` so the run
        fails closed. No override may consume it."""
        still, excused, _ = agg._drop_expired_fallbacks(["", EXPIRED], {}, {}, self.NAMES)
        assert still == [""]
        assert excused == [EXPIRED]

    def test_inputs_are_not_mutated(self):
        flagged = [EXPIRED, "x"]
        agg._drop_expired_fallbacks(flagged, {}, {}, self.NAMES)
        assert flagged == [EXPIRED, "x"]


class TestReviewPromptNamesWhatWasWithheld:
    def _prompt(self, monkeypatch, **kwargs) -> str:
        from utils.opus_review import review_data

        captured: dict = {}

        class _Done:
            returncode = 0
            stdout = '{"status": "ok", "reason": "fine"}'
            stderr = ""

        def _fake_run(argv, **kw):
            captured["prompt"] = kw["input"]
            return _Done()

        monkeypatch.setattr("utils.opus_review.subprocess.run", _fake_run)
        review_data({HEALTHY: 8.0}, [{"data": {HEALTHY: 8.0, EXPIRED: 164.0}}],
                    binary="claude", **kwargs)
        return captured["prompt"]

    def test_the_withheld_ids_are_listed_by_name(self, monkeypatch):
        prompt = self._prompt(monkeypatch, expired_ids={EXPIRED, "debt_gdp_ratio"})
        assert "WITHHELD" in prompt
        assert f"- {EXPIRED}" in prompt
        assert "- debt_gdp_ratio" in prompt

    def test_with_nothing_withheld_the_block_says_none(self, monkeypatch):
        prompt = self._prompt(monkeypatch)
        assert "WITHHELD" in prompt
        assert "(none this run)" in prompt

    def test_the_reviewer_is_not_told_to_hide_them(self, monkeypatch):
        """Landmine 57: calibrate a reviewer on what it can see; enforce the
        consequence in code. Never ask it to omit an id."""
        prompt = self._prompt(monkeypatch, expired_ids={EXPIRED}).lower()
        assert "re-checked" in prompt
        for phrase in ("do not report", "must not be reported", "do not list"):
            assert phrase not in prompt


class TestNewlyExpiredMessage:
    def _call(self, monkeypatch, tmp_path, alerts, previous):
        sent: list[tuple] = []
        monkeypatch.setattr(agg, "notify", lambda *a, **k: sent.append(a) or True)
        monkeypatch.setattr(agg, "STALE_FALLBACK_ALERT_STATE_PATH", tmp_path / "state.json")
        result = agg._notify_newly_expired(alerts, previous, today=date(2026, 12, 20))
        return result, sent

    def test_fires_the_night_the_figure_drops_out(self, monkeypatch, tmp_path):
        result, sent = self._call(monkeypatch, tmp_path, [_expired_alert()], {EXPIRED: 164.0})
        assert result is True
        assert len(sent) == 1
        assert EXPIRED in sent[0][2]
        assert "164.0" in sent[0][2]

    def test_is_silent_once_the_figure_has_left_the_previous_bundle(self, monkeypatch, tmp_path):
        """A dead source stays dead for months. Paging every night is how an
        alert channel gets muted."""
        result, sent = self._call(monkeypatch, tmp_path, [_expired_alert()], {HEALTHY: 8.0})
        assert result is False
        assert sent == []

    def test_fires_once_per_day_across_the_retry_run(self, monkeypatch, tmp_path):
        first, _ = self._call(monkeypatch, tmp_path, [_expired_alert()], {EXPIRED: 164.0})
        second, sent = self._call(monkeypatch, tmp_path, [_expired_alert()], {EXPIRED: 164.0})
        assert (first, second) == (True, False)
        assert sent == []


def _main_harness(tmp_path, monkeypatch, *, verdict: dict, extra_archive_data: dict | None = None):
    """A real `main()` run: one healthy indicator, one expired on day 61."""
    config = tmp_path / "config"
    data_dir = tmp_path / "data"
    archive_dir = data_dir / "archive"
    config.mkdir()
    data_dir.mkdir()
    archive_dir.mkdir()
    registry = {
        "version": "3.0",
        "indicators": [
            {"id": HEALTHY, "name": "Inflation", "domain": "macro", "cadence": "monthly",
             "parse": {"value_type": "percent"}},
            {"id": EXPIRED, "name": "Soybean oil", "domain": "food", "cadence": "daily",
             "parse": {"value_type": "price_bdt"}},
        ],
    }
    (config / "sources.json").write_text(json.dumps({"sources": {}}))
    registry_path = config / "sources-v3.json"
    registry_path.write_text(json.dumps(registry))

    now = datetime.now(timezone.utc)
    (data_dir / HEALTHY).mkdir()
    (data_dir / HEALTHY / f"{now:%Y-%m-%d}.json").write_text(json.dumps({
        "indicator_id": HEALTHY, "name": "Inflation", "domain": "macro", "cadence": "monthly",
        "scraped_at": now.isoformat(), "source_url": "https://example.test/cpi",
        "source_as_of": "2026-08-31", "value": 20.0, "value_type": "percent",
        "_provenance": "deterministic", "evidence": "August source observation",
    }))
    _write_expired_history(data_dir, now=now, good_age_days=61)

    archived_day = (now.date() - timedelta(days=1)).isoformat()
    archive_data = {HEALTHY: 8.0, "macro_cpi_headline": 8.0, EXPIRED: 164.0,
                    **(extra_archive_data or {})}
    archive = {
        "updated_at": "2026-08-25T00:00:00+00:00",
        "data": archive_data,
        "domains": {"macro": {HEALTHY: {"value": 8.0, "source_as_of": "2026-07-31",
                                        "source": "BBS", "evidence": "July observation"}}},
        "observations": {HEALTHY: {
            "metric_id": HEALTHY, "value": 8.0, "as_of": "2026-07-31", "unit": "%",
            "source": "BBS", "source_url": "https://example.test/cpi",
            "captured_at": "2026-08-25T00:00:00+00:00", "quality": "verified",
            "date_basis": "observation", "evidence": "July official source observation",
            "dependencies": [], "release_status": "final",
        }},
    }
    (archive_dir / f"latest_{archived_day}.json").write_text(json.dumps(archive))
    # Yesterday's accepted bundle: what a hard reject must leave untouched.
    (data_dir / "latest.json").write_text(json.dumps(archive))

    monkeypatch.setattr(agg, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(agg, "DATA_DIR", data_dir)
    monkeypatch.setattr(agg, "LATEST_PATH", data_dir / "latest.json")
    monkeypatch.setattr(agg, "ARCHIVE_DIR", archive_dir)
    monkeypatch.setattr(agg, "CONFIG_PATH", config / "sources.json")
    monkeypatch.setattr(agg, "SOURCES_V3_PATH", registry_path)
    monkeypatch.setattr(agg, "STALE_FALLBACK_ALERT_STATE_PATH", tmp_path / "alert-state.json")
    monkeypatch.setenv("ECONDELTA_DRY_RUN", "1")
    monkeypatch.setenv("ECONDELTA_SKIP_OPUS_REVIEW", "0")

    review_calls: list[dict] = []

    def _fake_review(*args, **kwargs):
        review_calls.append(kwargs)
        return verdict

    notes: list[tuple] = []
    monkeypatch.setattr(agg, "review_data", _fake_review)
    monkeypatch.setattr(agg, "notify", lambda *a, **k: notes.append(a) or True)
    return data_dir, review_calls, notes


def _reject(*, missing: list[str], anomalies: list[str] = ()) -> dict:
    return {
        "status": "reject",
        "reason": "fields vanished",
        "missing": list(missing),
        "anomalies": [{"indicator": i} for i in anomalies],
        "confidence": 0.9,
    }


class TestMainPublishesOverAWithheldFigure:
    def test_a_reject_naming_only_the_withheld_figure_publishes(self, tmp_path, monkeypatch):
        """The 20 Dec 2026 night. Before the fix this was `return 1`."""
        data_dir, _calls, notes = _main_harness(
            tmp_path, monkeypatch, verdict=_reject(missing=[EXPIRED])
        )
        assert agg.main() == 0
        published = json.loads((data_dir / "latest.json").read_text())
        assert published["data"][HEALTHY] == 20.0
        assert EXPIRED not in published["data"]
        assert EXPIRED not in published["observations"]
        titles = [n[1] for n in notes]
        assert "EconDelta published over an Opus reject (figures withheld on purpose)" in titles

    def test_the_excuse_never_writes_a_value(self, tmp_path, monkeypatch):
        data_dir, _calls, _notes = _main_harness(
            tmp_path, monkeypatch, verdict=_reject(missing=[EXPIRED])
        )
        assert agg.main() == 0
        published = json.loads((data_dir / "latest.json").read_text())
        assert 164.0 not in published["data"].values()
        assert all(
            entry.get("value") != 164.0
            for domain in published["domains"].values()
            for entry in domain.values()
        )

    def test_another_missing_figure_still_hard_rejects(self, tmp_path, monkeypatch):
        """The excuse is for the run's own record only. A field that vanished
        for any other reason keeps yesterday's bundle, exactly as before."""
        data_dir, _calls, notes = _main_harness(
            tmp_path, monkeypatch,
            verdict=_reject(missing=[EXPIRED, "call_money_rate_14d"]),
            extra_archive_data={"call_money_rate_14d": 9.1},
        )
        before = (data_dir / "latest.json").read_text()
        assert agg.main() == 1
        assert (data_dir / "latest.json").read_text() == before
        body = next(n[2] for n in notes if n[1] == "EconDelta Opus review rejected today's data")
        assert "call_money_rate_14d" in body
        # The alert must say what was excused, or it reads as a smaller
        # problem than the one that blocked the run (landmine 57).
        assert f"withheld figures excused: ['{EXPIRED}']" in body

    def test_a_real_anomaly_beside_it_is_still_quarantined(self, tmp_path, monkeypatch):
        data_dir, _calls, _notes = _main_harness(
            tmp_path, monkeypatch,
            verdict=_reject(missing=[EXPIRED], anomalies=[HEALTHY]),
        )
        assert agg.main() == 0
        published = json.loads((data_dir / "latest.json").read_text())
        assert published["data"][HEALTHY] == 8.0
        assert published["observations"][HEALTHY]["quality"] == "held"
        assert EXPIRED not in published["data"]
        titles = [n[1] for n in _notes]
        assert "EconDelta: Opus flagged figures the pipeline withheld on purpose" in titles

    def test_withheld_figures_do_not_count_toward_breadth(self, tmp_path, monkeypatch):
        """Breadth measures how much of today's DATA the reviewer distrusts. A
        figure the pipeline withheld is not today's data."""
        monkeypatch.setattr("utils.observations.MAX_QUARANTINE_FIELDS", 1)
        data_dir, _calls, _notes = _main_harness(
            tmp_path, monkeypatch,
            verdict=_reject(missing=[EXPIRED], anomalies=[HEALTHY]),
        )
        assert agg.main() == 0
        published = json.loads((data_dir / "latest.json").read_text())
        assert published["data"][HEALTHY] == 8.0

    def test_the_reviewer_is_told_what_was_withheld(self, tmp_path, monkeypatch):
        _data_dir, calls, _notes = _main_harness(
            tmp_path, monkeypatch,
            verdict={"status": "ok", "reason": "fine", "missing": [], "anomalies": [],
                     "confidence": 0.9},
        )
        assert agg.main() == 0
        assert EXPIRED in set(calls[0]["expired_ids"])

    def test_the_drop_out_is_announced_once(self, tmp_path, monkeypatch):
        _data_dir, _calls, notes = _main_harness(
            tmp_path, monkeypatch,
            verdict={"status": "ok", "reason": "fine", "missing": [], "anomalies": [],
                     "confidence": 0.9},
        )
        assert agg.main() == 0
        dropped = [n for n in notes if "dropped out" in n[1].lower()]
        assert len(dropped) == 1
        assert EXPIRED in dropped[0][2]
