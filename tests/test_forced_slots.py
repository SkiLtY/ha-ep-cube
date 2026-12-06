"""Forced charge / forced discharge TOU slots (firmware V1.3.8, issue #27).

The fixture is a real getSwitchMode captured by the reporter with a forced
discharge slot 22:30-23:29 (stop at 10%, 7.6 kW) set in the app.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from custom_components.ep_cube.api import FORCED_SLOT_KEYS, payload_from_switch_mode_read
from custom_components.ep_cube.tou_schedule import (
    FORCED_CHARGE,
    FORCED_DISCHARGE,
    forced_rows,
    parse_forced_slot,
    parse_schedule,
)

FIXTURE = Path(__file__).parent / "fixtures" / "get_switch_mode_forced_discharge.json"
SLOT = "22:30_23:29_0|10|7.6"


@pytest.fixture
def captured() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class TestWriteKeepsForcedSlots:
    def test_forced_discharge_survives_a_rewrite(self, captured):
        payload = payload_from_switch_mode_read("5613", captured)
        assert payload["forcedDischargeTimeList"] == [SLOT]
        assert payload["forcedDischargeTimeListNonWorkDay"] == [SLOT]

    def test_empty_forced_lists_are_not_sent(self, captured):
        # Only non-empty lists are carried, so a cube without forced slots gets the
        # same body as before this change.
        payload = payload_from_switch_mode_read("5613", captured)
        assert "forcedChargeTimeList" not in payload
        assert "dayLightForcedDischargeTimeList" not in payload

    def test_cube_without_forced_slots_is_unchanged(self, get_switch_mode):
        payload = payload_from_switch_mode_read("5613", get_switch_mode)
        assert not set(FORCED_SLOT_KEYS) & set(payload)

    def test_forced_charge_and_clock_change_lists_are_carried(self, captured):
        captured = {
            **captured,
            "forcedChargeTimeList": ["01:00_02:00_0|80|5.0"],
            "dayLightForcedDischargeTimeListNonWorkDay": ["20:00_21:00_0|20|3.0"],
        }
        payload = payload_from_switch_mode_read("5613", captured)
        assert payload["forcedChargeTimeList"] == ["01:00_02:00_0|80|5.0"]
        assert payload["dayLightForcedDischargeTimeListNonWorkDay"] == ["20:00_21:00_0|20|3.0"]

    def test_overrides_still_win(self, captured):
        payload = payload_from_switch_mode_read(
            "5613", captured, overrides={"forcedDischargeTimeList": []}
        )
        assert payload["forcedDischargeTimeList"] == []

    def test_other_unknown_keys_are_still_not_copied(self, captured):
        # Blind pass-through is deliberately not done: only the known forced lists.
        payload = payload_from_switch_mode_read("5613", captured)
        for key in ("weekdaySchedule", "winterProtect", "dynamicPriceBinding"):
            assert key not in payload


class TestParse:
    def test_slot_fields(self):
        slot = parse_forced_slot(FORCED_DISCHARGE, "work_days", SLOT)
        assert (slot.start, slot.end, slot.soc, slot.power_kw) == (22 * 60 + 30, 23 * 60 + 29, 10.0, 7.6)

    @pytest.mark.parametrize("raw", [None, 5, "garbage", "22:30", "xx:yy_23:00_0|1|2"])
    def test_bad_strings_are_skipped(self, raw):
        assert parse_forced_slot(FORCED_CHARGE, "work_days", raw) is None

    def test_missing_soc_and_power_are_none(self):
        slot = parse_forced_slot(FORCED_CHARGE, "work_days", "01:00_02:00_0.5")
        assert slot.soc is None and slot.power_kw is None

    def test_schedule_lists_both_day_sets(self, captured):
        schedule = parse_schedule(captured)
        assert [(s.kind, s.days) for s in schedule.forced] == [
            (FORCED_DISCHARGE, "non_work_days"),
            (FORCED_DISCHARGE, "work_days"),
        ]

    def test_bands_are_not_affected(self, captured):
        schedule = parse_schedule(captured)
        assert all(slot.band == "off_peak" for slot in schedule.work_days.slots)

    def test_rows(self, captured):
        rows = forced_rows(parse_schedule(captured))
        assert {
            "days": "work_days",
            "type": FORCED_DISCHARGE,
            "start": "22:30",
            "end": "23:29",
            "soc": 10.0,
            "power_kw": 7.6,
        } in rows

    def test_clock_change_set_is_used_when_active(self, captured):
        captured = {
            **captured,
            "dayLightSavingTime": True,
            "dayLightForcedChargeTimeList": ["03:00_04:00_0|90|5.0"],
        }
        rows = forced_rows(parse_schedule(captured))
        assert [(r["type"], r["start"]) for r in rows] == [(FORCED_CHARGE, "03:00")]

    def test_cube_without_forced_slots(self, get_switch_mode):
        assert forced_rows(parse_schedule(get_switch_mode)) == []
