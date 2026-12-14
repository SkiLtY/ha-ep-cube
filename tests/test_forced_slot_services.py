"""Setting and clearing Time of Use forced charge / discharge slots (issue #30).

The app saves slots through the four schedule objects of getSwitchMode
(weekdaySchedule, weekendSchedule and the clock-change pair), never the flat
`forcedChargeTimeList` strings; on 13 Dec 2026 the cloud ignored a flat clear and
rejected a flat add. On 14 Dec 2026 the schedule objects were saved only by a write
that put the cube in Time of Use mode, so the services write in TOU and switch back.
Shapes below are endurance's read of 11 Dec 2026; slots are sent the way the web
portal sends them (SoC and power as strings).
"""
from __future__ import annotations

import copy
from datetime import time
from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.exceptions import HomeAssistantError

from custom_components.ep_cube.api import FORCED_SLOT_KEYS, EPCubeError
from custom_components.ep_cube.const import DOMAIN, WORK_STATUS_TOU
from custom_components.ep_cube.forced_slots import (
    DAYS_ALL,
    DAYS_NON_WORK,
    DAYS_WORK,
    KIND_ALL,
    ForcedSlotError,
    add_slot,
    build_item,
    clear_slots,
    flat_lists,
    mismatches,
)
from custom_components.ep_cube.tou_schedule import FORCED_CHARGE, FORCED_DISCHARGE

_BANDS = (
    "offPeakTimeList", "midPeakTimeList", "peakTimeList",
    "offPeakTimeListNonWorkDay", "midPeakTimeListNonWorkDay", "peakTimeListNonWorkDay",
)
LEFTOVER = {"startTime": "16:26", "endTime": "16:31", "soc": 10, "power": 7.6}
LEFTOVER_SENT = {"startTime": "16:26", "endTime": "16:31", "soc": "10", "power": "7.6"}
_SCHEDULE_KEYS = ("weekdaySchedule", "weekendSchedule",
                  "weekdayScheduleDaylight", "weekendScheduleDaylight")


def _schedule(days, **extra):
    return {"offPeakTimeList": [], "peakTimeList": [], "midPeakTimeList": [],
            "forcedChargeList": [], "forcedDischargeList": [], "activeWeek": days, **extra}


@pytest.fixture
def bare(get_switch_mode):
    """The standard read with no bands and the four schedule objects of V1.3.8."""
    return {
        **get_switch_mode,
        **{key: [] for key in _BANDS},
        "weekdaySchedule": _schedule([1, 2, 3, 4, 5]),
        "weekendSchedule": _schedule([7, 6]),
        "weekdayScheduleDaylight": _schedule([1, 2, 3, 4, 5]),
        "weekendScheduleDaylight": _schedule([6, 7]),
    }


def _add(mode, **kw):
    args = {"kind": FORCED_CHARGE, "days": DAYS_ALL, "start": time(16, 9),
            "end": time(16, 15), "soc": 100, "power_kw": 7.6}
    args.update(kw)
    return add_slot(mode, **args)


SLOT = {"startTime": "16:09", "endTime": "16:15", "soc": 100, "power": 7.6}
SENT = {"startTime": "16:09", "endTime": "16:15", "soc": "100", "power": "7.6"}


class TestAdd:
    def test_item_shape(self):
        assert build_item(time(16, 9), time(16, 15), 100, 7.6) == SLOT
        assert build_item(time(1, 0), time(2, 0), 80, 3)["power"] == 3.0

    def test_both_day_groups_by_default(self, bare):
        out = _add(bare)
        assert set(out) == {"weekdaySchedule", "weekendSchedule",
                            "weekdayScheduleDaylight", "weekendScheduleDaylight"}
        assert out["weekdaySchedule"]["forcedChargeList"] == [SENT]
        assert out["weekendSchedule"]["forcedChargeList"] == [SENT]
        assert out["weekdayScheduleDaylight"]["forcedChargeList"] == []

    def test_one_day_group(self, bare):
        out = _add(bare, kind=FORCED_DISCHARGE, days=DAYS_NON_WORK,
                   start=time(16, 26), end=time(16, 31), soc=10)
        assert out["weekendSchedule"]["forcedDischargeList"] == [LEFTOVER_SENT]
        assert out["weekdaySchedule"]["forcedDischargeList"] == []

    def test_days_go_back_as_read_and_the_read_is_untouched(self, bare):
        out = _add(bare)
        assert out["weekendSchedule"]["activeWeek"] == [7, 6]
        assert bare["weekendSchedule"]["forcedChargeList"] == []
        assert bare["weekendSchedule"]["activeWeek"] == [7, 6]

    def test_keeps_existing_slots_in_time_order(self, bare):
        later = {"startTime": "18:00", "endTime": "19:00", "soc": 90, "power": 3.0}
        bare["weekdaySchedule"]["forcedChargeList"] = [later]
        out = _add(bare, days=DAYS_WORK)
        assert out["weekdaySchedule"]["forcedChargeList"] == [
            SENT, {"startTime": "18:00", "endTime": "19:00", "soc": "90", "power": "3"}]

    def test_goes_into_the_clock_change_set_while_it_is_on(self, bare):
        out = _add({**bare, "dayLightSavingTime": True}, days=DAYS_WORK)
        assert out["weekdayScheduleDaylight"]["forcedChargeList"] == [SENT]
        assert out["weekdaySchedule"]["forcedChargeList"] == []

    def test_overlapping_another_forced_slot_is_refused(self, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [
            {"startTime": "16:00", "endTime": "16:10", "soc": 10, "power": 7.6}
        ]
        with pytest.raises(ForcedSlotError, match="overlaps forcedDischargeList 16:00-16:10"):
            _add(bare)

    def test_overlap_only_counts_on_the_same_days(self, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        out = _add(bare, days=DAYS_NON_WORK, start=time(16, 20), end=time(16, 40))
        assert out["weekendSchedule"]["forcedChargeList"]

    def test_touching_slots_do_not_overlap(self, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [
            {"startTime": "16:00", "endTime": "16:09", "soc": 10, "power": 7.6}
        ]
        assert _add(bare, days=DAYS_WORK)

    def test_overlapping_a_band_that_runs_past_midnight_is_refused(self, bare):
        bare["weekdaySchedule"]["offPeakTimeList"] = ["23:30_05:30_0.10"]
        with pytest.raises(ForcedSlotError, match="offPeakTimeList"):
            _add(bare, start=time(1, 0), end=time(2, 0), days=DAYS_WORK)

    def test_end_before_start_is_refused(self, bare):
        with pytest.raises(ForcedSlotError, match="split a slot"):
            _add(bare, start=time(23, 0), end=time(1, 0))

    @pytest.mark.parametrize(("soc", "power"), [(4, 7.6), (101, 7.6), (50, 0), (50, 7.7)])
    def test_limits(self, bare, soc, power):
        with pytest.raises(ForcedSlotError):
            _add(bare, soc=soc, power_kw=power)

    def test_older_firmware_without_schedule_objects(self, get_switch_mode):
        with pytest.raises(ForcedSlotError, match="V1.3.8"):
            _add(get_switch_mode)


class TestClear:
    def test_every_matching_slot_goes(self, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        bare["weekendScheduleDaylight"]["forcedChargeList"] = [SLOT]
        out = clear_slots(bare, kind=KIND_ALL, days=DAYS_ALL)
        assert all(not s["forcedChargeList"] and not s["forcedDischargeList"]
                   for s in out.values())

    def test_by_type_and_days(self, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        bare["weekendSchedule"]["forcedDischargeList"] = [LEFTOVER]
        bare["weekdaySchedule"]["forcedChargeList"] = [SLOT]
        out = clear_slots(bare, kind=FORCED_DISCHARGE, days=DAYS_WORK)
        assert out["weekdaySchedule"]["forcedDischargeList"] == []
        assert out["weekdaySchedule"]["forcedChargeList"] == [SENT]
        assert out["weekendSchedule"]["forcedDischargeList"] == [LEFTOVER_SENT]

    def test_nothing_to_clear(self, bare):
        assert clear_slots(bare, kind=KIND_ALL, days=DAYS_ALL) == {}


class TestFlatAndCheck:
    def test_flat_lists_match_the_cubes_strings(self, bare):
        out = _add(bare, days=DAYS_WORK, start=time(19, 33), end=time(19, 38), soc=30, power_kw=3)
        flat = flat_lists(out)
        assert flat["forcedChargeTimeList"] == ["19:33_19:38_0|30|3"]
        assert flat["forcedChargeTimeListNonWorkDay"] == []
        assert set(flat) == set(FORCED_SLOT_KEYS)

    def test_mismatches(self, bare):
        out = _add(bare, days=DAYS_WORK)
        assert mismatches(out, out) == []
        # The cube reads numbers back in its own form; that still matches.
        readback = {**bare, "weekdaySchedule": {**bare["weekdaySchedule"], "forcedChargeList": [
            {"startTime": "16:09", "endTime": "16:15", "soc": "100", "power": "7.60"}]}}
        assert mismatches(out, readback) == []
        assert mismatches(out, bare) == [
            "weekdaySchedule.forcedChargeList: requested=[('16:09', '16:15', 100, 7.6)] got=[]"
        ]


# ----------------------------------------------------------------------
# The services
# ----------------------------------------------------------------------
@pytest.fixture
async def setup_integration(hass, mock_config_entry, fake_client, bare):
    fake_client.get_switch_mode = AsyncMock(side_effect=lambda: copy.deepcopy(bare))
    fake_client.switch_mode = AsyncMock(side_effect=_cube_write(bare))
    entry = mock_config_entry()
    entry.add_to_hass(hass)
    with (
        patch("custom_components.ep_cube.EPCubeClient", return_value=fake_client),
        patch(
            "custom_components.ep_cube.make_reauth_callback",
            return_value=AsyncMock(return_value=None),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry
        if entry.state == config_entries.ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)


def _cube_write(state, *, saves_schedule=True):
    """A fake switchMode that acts like the real cloud: it takes the mode, but
    saves the schedule objects only from a write that puts the cube in TOU."""

    async def _write(payload, **_kw):
        if saves_schedule and payload["workStatus"] == WORK_STATUS_TOU:
            for key in _SCHEDULE_KEYS:
                if key in payload:
                    state[key] = copy.deepcopy(payload[key])
        state["workStatus"] = payload["workStatus"]
        return copy.deepcopy(state)

    return _write


SET = {"type": "charge", "start": "16:09", "end": "16:15", "soc": 100, "power_kw": 7.6}


def _payloads(fake_client):
    return [c.args[0] for c in fake_client.switch_mode.await_args_list]


class TestSetService:
    async def test_writes_in_tou_then_switches_back(
        self, hass, setup_integration, fake_client, bare
    ):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        bare["forcedDischargeTimeList"] = ["16:26_16:31_0|10|7.6"]
        assert bare["workStatus"] == "1"
        fake_client.switch_mode.reset_mock()
        await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        tou, back = _payloads(fake_client)
        assert tou["workStatus"] == WORK_STATUS_TOU
        assert tou["weatherWatch"] == "0"   # the cloud refuses a body without it
        assert tou["weekdaySchedule"]["forcedChargeList"] == [SENT]
        assert tou["weekdaySchedule"]["forcedDischargeList"] == [LEFTOVER_SENT]
        assert tou["weekendSchedule"]["forcedChargeList"] == [SENT]
        assert not set(FORCED_SLOT_KEYS) & set(tou)
        assert back["workStatus"] == "1"
        assert bare["workStatus"] == "1"
        assert bare["weekdaySchedule"]["forcedChargeList"] == [SENT]

    async def test_a_cube_already_in_tou_gets_one_write(
        self, hass, setup_integration, fake_client, bare
    ):
        bare["workStatus"] = WORK_STATUS_TOU
        fake_client.switch_mode.reset_mock()
        await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        (tou,) = _payloads(fake_client)
        assert tou["workStatus"] == WORK_STATUS_TOU
        assert bare["weekendSchedule"]["forcedChargeList"] == [SENT]

    async def test_switches_back_even_when_the_tou_write_fails(
        self, hass, setup_integration, fake_client, bare
    ):
        write = _cube_write(bare)

        async def _fail_tou(payload, **kw):
            if payload["workStatus"] == WORK_STATUS_TOU:
                bare["workStatus"] = WORK_STATUS_TOU   # the cloud switched, then failed
                raise EPCubeError("Failure")
            return await write(payload, **kw)

        fake_client.switch_mode.side_effect = _fail_tou
        fake_client.switch_mode.reset_mock()
        with pytest.raises(HomeAssistantError, match="could not write the forced slot"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        assert [p["workStatus"] for p in _payloads(fake_client)] == [WORK_STATUS_TOU, "1"]
        assert bare["workStatus"] == "1"

    async def test_a_failed_switch_back_is_reported(
        self, hass, setup_integration, fake_client, bare, caplog
    ):
        write = _cube_write(bare)

        async def _fail_back(payload, **kw):
            if payload["workStatus"] != WORK_STATUS_TOU:
                raise EPCubeError("Failure")
            return await write(payload, **kw)

        fake_client.switch_mode.side_effect = _fail_back
        with pytest.raises(HomeAssistantError, match="could not write the forced slot"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        assert "could not switch the cube back to mode 1" in caplog.text

    async def test_refused_while_predbat_is_in_control(self, hass, setup_integration, fake_client):
        fake_client.switch_mode.reset_mock()
        hass.states.async_set("switch.predbat_set_read_only", "off")
        with pytest.raises(HomeAssistantError, match="Predbat is controlling this cube"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        fake_client.switch_mode.assert_not_awaited()

    async def test_overlap_is_refused_without_a_write(
        self, hass, setup_integration, fake_client, bare
    ):
        bare["weekdaySchedule"]["forcedDischargeList"] = [
            {"startTime": "16:00", "endTime": "16:10", "soc": 10, "power": 7.6}
        ]
        fake_client.switch_mode.reset_mock()
        with pytest.raises(vol.Invalid, match="overlaps"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        fake_client.switch_mode.assert_not_awaited()

    async def test_a_failed_write_is_reported(self, hass, setup_integration, fake_client):
        fake_client.switch_mode.side_effect = EPCubeError("Failure")
        with pytest.raises(HomeAssistantError, match="could not write the forced slot"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)

    async def test_a_write_the_cube_ignores_is_reported(
        self, hass, setup_integration, fake_client, bare
    ):
        fake_client.switch_mode.side_effect = _cube_write(bare, saves_schedule=False)
        fake_client.switch_mode.reset_mock()
        with pytest.raises(HomeAssistantError, match="not reflected in read-back"):
            await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        assert bare["workStatus"] == "1"

    async def test_a_running_override_keeps_the_new_slot(self, hass, setup_integration, bare):
        shim = hass.data[DOMAIN][setup_integration.entry_id]["shim"]
        await hass.services.async_call(
            DOMAIN, "force_charge", {"duration_minutes": 30, "target_pct": 80}, blocking=True
        )
        assert shim.is_active
        mode = bare["workStatus"]
        await hass.services.async_call(DOMAIN, "set_forced_slot", SET, blocking=True)
        assert bare["workStatus"] == mode
        assert shim._baseline["forcedChargeTimeList"] == ["16:09_16:15_0|100|7.6"]
        await hass.services.async_call(DOMAIN, "force_charge_stop", {}, blocking=True)

    @pytest.mark.parametrize(
        "bad",
        [
            {"type": "export"},
            {"soc": 4},
            {"soc": 101},
            {"power_kw": 0},
            {"power_kw": 8},
            {"days": "weekends"},
            {"start": "25:00"},
        ],
    )
    async def test_schema_rejects_bad_input(self, hass, setup_integration, bad):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(DOMAIN, "set_forced_slot", {**SET, **bad}, blocking=True)


class TestClearService:
    async def test_clears_through_the_schedule_objects(
        self, hass, setup_integration, fake_client, bare
    ):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        fake_client.switch_mode.reset_mock()
        await hass.services.async_call(DOMAIN, "clear_forced_slots", {}, blocking=True)
        tou, back = _payloads(fake_client)
        assert tou["workStatus"] == WORK_STATUS_TOU
        assert tou["weekdaySchedule"]["forcedDischargeList"] == []
        assert not set(FORCED_SLOT_KEYS) & set(tou)
        assert back["workStatus"] == "1"
        assert bare["weekdaySchedule"]["forcedDischargeList"] == []

    async def test_refused_while_predbat_is_in_control(
        self, hass, setup_integration, fake_client, bare
    ):
        # Saving switches the cube to TOU for a moment, which would upset a
        # Predbat charge or export.
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        fake_client.switch_mode.reset_mock()
        hass.states.async_set("switch.predbat_set_read_only", "off")
        with pytest.raises(HomeAssistantError, match="Predbat is controlling this cube"):
            await hass.services.async_call(DOMAIN, "clear_forced_slots", {}, blocking=True)
        fake_client.switch_mode.assert_not_awaited()

    async def test_nothing_to_clear_writes_nothing(self, hass, setup_integration, fake_client):
        fake_client.switch_mode.reset_mock()
        await hass.services.async_call(DOMAIN, "clear_forced_slots", {}, blocking=True)
        fake_client.switch_mode.assert_not_awaited()

    async def test_by_type(self, hass, setup_integration, fake_client, bare):
        bare["weekdaySchedule"]["forcedDischargeList"] = [LEFTOVER]
        bare["weekdaySchedule"]["forcedChargeList"] = [SLOT]
        fake_client.switch_mode.reset_mock()
        await hass.services.async_call(
            DOMAIN, "clear_forced_slots", {"type": "charge"}, blocking=True
        )
        payload = _payloads(fake_client)[0]
        assert payload["weekdaySchedule"]["forcedChargeList"] == []
        assert payload["weekdaySchedule"]["forcedDischargeList"] == [LEFTOVER_SENT]
