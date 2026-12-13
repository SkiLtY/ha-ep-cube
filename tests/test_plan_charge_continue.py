"""A charge taken from Predbat's plan that reaches its end carries on while the plan
still charges now.

Predbat calls `ep_cube.charge_start` once and skips the repeat while its own charge
window is unchanged. On 13 Dec 2026 the plan at 00:30 paused at 60% from 01:30, so
the integration's Backup charge was set to end at 01:30; the 01:05 plan charged on
to 05:30 but no new call came, and the battery stopped at 54%. The revert timer now
asks the plan again before it ends a charge.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest
from homeassistant.util import dt as dt_util

from custom_components.ep_cube.api import EPCubeError
from custom_components.ep_cube.const import (
    FORCE_CHARGE_MODE_BACKUP,
    FORCE_EXPORT_MODE_DYNAMIC,
)
from custom_components.ep_cube.predbat_state import (
    PredbatPlan,
    PredbatWindow,
    charge_from_plan,
)
from custom_components.ep_cube.services import KIND_CHARGE, PredbatShim


@pytest.fixture
def backup_shim(hass, fake_client):
    status = MagicMock()
    status.data = MagicMock(soc_pct=54.0, grid_power_w=7000.0, battery_power_w=6500.0)
    instance = PredbatShim(
        hass=hass, entry_id="test-entry", client=fake_client,
        force_export_mode=FORCE_EXPORT_MODE_DYNAMIC,
        force_charge_mode=FORCE_CHARGE_MODE_BACKUP,
        status_coordinator=status,
    )
    yield instance
    instance.cancel_revert_timer()
    instance._cancel_charge_check()


def _write(fake_client, n: int) -> dict:
    return fake_client.switch_mode.await_args_list[n].args[0]


def _iso(when: datetime) -> str:
    return dt_util.as_utc(when).strftime("%Y-%m-%dT%H:%M:%S+0000")


def _publish_plan(hass, *, start, end, limit, curve, read_only="off"):
    """Publish Predbat's entities the way Predbat does."""
    hass.states.async_set("predbat.best_charge_start", start.strftime("%H:%M:%S"),
                          {"timestamp": _iso(start)})
    hass.states.async_set("predbat.best_charge_end", end.strftime("%H:%M:%S"),
                          {"timestamp": _iso(end)})
    hass.states.async_set("predbat.best_charge_limit", str(limit),
                          {"results": {_iso(k): v for k, v in curve.items()}})
    hass.states.async_set("switch.predbat_set_read_only", read_only)


def _slot_start(now: datetime) -> datetime:
    """The half-hour slot running at `now`."""
    return now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)


class TestCarryOnWhenThePlanStillCharges:
    async def test_the_charge_carries_on_to_the_new_plans_end(self, hass, backup_shim, fake_client):
        now = dt_util.utcnow()
        slot = _slot_start(now)
        # The charge the integration started ends now (it was taken from an older plan).
        await backup_shim.charge_start(end_time=now + timedelta(minutes=5),
                                       target_soc_pct=100, from_plan=True)
        # The newer plan charges on to 100% for another three hours.
        new_end = slot + timedelta(hours=3)
        _publish_plan(hass, start=slot, end=new_end, limit=100, curve={
            slot - timedelta(hours=1): 0, slot: 100, new_end: 0,
        })
        await backup_shim._on_revert_timer(now)

        assert fake_client.switch_mode.await_count == 2          # start, carry on
        assert _write(fake_client, 1)["workStatus"] == "3"       # still Backup
        assert _write(fake_client, 1)["backupPowerReserveSoc"] == "100"
        override = backup_shim._active_override
        assert override["kind"] == KIND_CHARGE
        assert override["end_time"] == new_end
        assert override["from_plan"] is True
        assert backup_shim._revert_unsub is not None              # a new end is armed

    async def test_the_target_follows_the_plan(self, hass, backup_shim, fake_client):
        now = dt_util.utcnow()
        slot = _slot_start(now)
        await backup_shim.charge_start(end_time=now + timedelta(minutes=5),
                                       target_soc_pct=100, from_plan=True)
        new_end = slot + timedelta(hours=1)
        _publish_plan(hass, start=slot, end=new_end, limit=78, curve={
            slot: 78, new_end: 0,
        })
        await backup_shim._on_revert_timer(now)
        assert _write(fake_client, 1)["backupPowerReserveSoc"] == "78"


class TestEndWhenItCannotCarryOn:
    async def _start(self, backup_shim, *, from_plan=True):
        now = dt_util.utcnow()
        await backup_shim.charge_start(end_time=now + timedelta(minutes=5),
                                       target_soc_pct=100, from_plan=from_plan)
        return now

    async def test_the_plan_no_longer_charges_now(self, hass, backup_shim, fake_client):
        now = await self._start(backup_shim)
        slot = _slot_start(now)
        _publish_plan(hass, start=slot + timedelta(hours=20), end=slot + timedelta(hours=21),
                      limit=100, curve={slot: 0, slot + timedelta(hours=20): 100,
                                        slot + timedelta(hours=21): 0})
        await backup_shim._on_revert_timer(now)
        assert fake_client.switch_mode.await_count == 2
        assert _write(fake_client, 1)["workStatus"] != "3"         # back to the baseline
        assert backup_shim._active_override is None

    async def test_predbat_in_read_only_mode(self, hass, backup_shim, fake_client):
        now = await self._start(backup_shim)
        slot = _slot_start(now)
        _publish_plan(hass, start=slot, end=slot + timedelta(hours=3), limit=100,
                      curve={slot: 100, slot + timedelta(hours=3): 0}, read_only="on")
        await backup_shim._on_revert_timer(now)
        assert _write(fake_client, 1)["workStatus"] != "3"
        assert backup_shim._active_override is None

    async def test_a_charge_not_from_the_plan_ends_on_time(self, hass, backup_shim, fake_client):
        # ep_cube.force_charge: the user's own charge ends when they said.
        now = await self._start(backup_shim, from_plan=False)
        slot = _slot_start(now)
        _publish_plan(hass, start=slot, end=slot + timedelta(hours=3), limit=100,
                      curve={slot: 100, slot + timedelta(hours=3): 0})
        await backup_shim._on_revert_timer(now)
        assert _write(fake_client, 1)["workStatus"] != "3"
        assert backup_shim._active_override is None

    async def test_no_plan_published(self, hass, backup_shim, fake_client):
        now = await self._start(backup_shim)
        hass.states.async_set("switch.predbat_set_read_only", "off")
        await backup_shim._on_revert_timer(now)
        assert _write(fake_client, 1)["workStatus"] != "3"
        assert backup_shim._active_override is None

    async def test_the_plan_ends_within_a_minute(self, hass, backup_shim, fake_client):
        now = await self._start(backup_shim)
        slot = _slot_start(now)
        soon = now + timedelta(seconds=30)
        _publish_plan(hass, start=slot, end=soon, limit=100, curve={slot: 100, soon: 0})
        await backup_shim._on_revert_timer(now)
        assert _write(fake_client, 1)["workStatus"] != "3"

    async def test_a_failed_carry_on_write_still_ends_the_charge(
        self, hass, backup_shim, fake_client
    ):
        now = await self._start(backup_shim)
        slot = _slot_start(now)
        _publish_plan(hass, start=slot, end=slot + timedelta(hours=3), limit=100,
                      curve={slot: 100, slot + timedelta(hours=3): 0})
        ok = fake_client.switch_mode.side_effect
        calls = {"n": 0}

        async def fail_once(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise EPCubeError("cloud said no")
            return await ok(*args, **kwargs) if ok else None

        fake_client.switch_mode.side_effect = fail_once
        await backup_shim._on_revert_timer(now)
        assert fake_client.switch_mode.await_count == 3            # start, failed, revert
        assert _write(fake_client, 2)["workStatus"] != "3"
        assert backup_shim._active_override is None


class TestChargeFromPlan:
    START = datetime(2026, 12, 13, 1, 0, tzinfo=dt_util.UTC)

    def _plan(self, **kw) -> PredbatPlan:
        base = dict(
            charge_enabled=True,
            charge_window=PredbatWindow(start=self.START, end=self.START + timedelta(hours=1)),
            charge_limit_pct=100,
            discharge_enabled=False,
            discharge_window=None,
            discharge_target_soc_pct=None,
            discharge_planned_end_soc_pct=None,
            charge_run_end=None,
            charge_run_limit_pct=None,
            charge_hold_end=self.START + timedelta(hours=4),
        )
        base.update(kw)
        return PredbatPlan(**base)

    def test_no_charge_running_now_gives_nothing(self):
        assert charge_from_plan(self._plan(charge_hold_end=None)) is None

    def test_no_window_gives_nothing(self):
        assert charge_from_plan(self._plan(charge_enabled=False, charge_window=None)) is None

    def test_the_run_carries_past_the_slot(self):
        end = self.START + timedelta(hours=3)
        assert charge_from_plan(self._plan(charge_run_end=end, charge_run_limit_pct=99)) == (
            end, 99.0)

    def test_never_past_the_plans_charge(self):
        hold = self.START + timedelta(minutes=30)
        assert charge_from_plan(self._plan(charge_hold_end=hold)) == (hold, 100.0)
