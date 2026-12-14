"""Forced charge and forced discharge slots in the Time of Use schedule.

Firmware V1.3.8 added these to the TOU schedule. `getSwitchMode` reports them two
ways: flat strings (`forcedChargeTimeList ["16:09_16:15_0|100|7.6"]`) and, inside
four schedule objects, as items:

    weekdaySchedule: {
        "offPeakTimeList": [...], "midPeakTimeList": [...], "peakTimeList": [...],
        "forcedChargeList": [{"startTime": "16:09", "endTime": "16:15",
                              "soc": 100, "power": 7.6}],
        "forcedDischargeList": [],
        "activeWeek": [1, 2, 3, 4, 5],
    }

with `weekendSchedule` for non-work days and `weekdayScheduleDaylight` /
`weekendScheduleDaylight` for the clock-change set. Slots are saved through the
schedule objects only: the app's switchMode request has no flat forced lists, and a
live test on 13 Dec 2026 showed the cloud ignores (or rejects) changes to the flat
ones. The cloud also only saves the schedule when the same write puts the cube in
Time of Use mode (14 Dec 2026): with any other mode it answers "Success" and keeps
the old slots. So services.py writes in TOU, then switches back to the mode the cube
was in; the slots are kept.

A charge slot charges from the grid at the set power until the battery reaches the
SoC; a discharge slot exports at that power down to the SoC. They only run while
the cube is in Time of Use mode.

This module works out the new schedule objects; services.py writes them. Nothing
here talks to the cube.
"""
from __future__ import annotations

import copy
from datetime import time
from typing import Any

from .tou_schedule import FORCED_CHARGE, FORCED_DISCHARGE, parse_slot

DAYS_WORK = "work_days"
DAYS_NON_WORK = "non_work_days"
DAYS_ALL = "all"
DAY_GROUPS = (DAYS_WORK, DAYS_NON_WORK)

KIND_ALL = "all"
KINDS = (FORCED_CHARGE, FORCED_DISCHARGE)

# The app's limits: SoC 5-100 %, power 0-7.6 kW.
MIN_SOC = 5
MAX_SOC = 100
MAX_POWER_KW = 7.6

_DAY_MINUTES = 24 * 60

# (days, clock-change set) -> schedule object key
_SCHEDULE_KEYS = {
    (DAYS_WORK, False): "weekdaySchedule",
    (DAYS_NON_WORK, False): "weekendSchedule",
    (DAYS_WORK, True): "weekdayScheduleDaylight",
    (DAYS_NON_WORK, True): "weekendScheduleDaylight",
}
SCHEDULE_KEYS = tuple(_SCHEDULE_KEYS.values())

_ITEM_KEYS = {FORCED_CHARGE: "forcedChargeList", FORCED_DISCHARGE: "forcedDischargeList"}
_BAND_KEYS = ("offPeakTimeList", "midPeakTimeList", "peakTimeList")


class ForcedSlotError(ValueError):
    """The slot can't be added or cleared as asked."""


def schedule_key(days: str, *, dst: bool = False) -> str:
    return _SCHEDULE_KEYS[(days, dst)]


def item_key(kind: str) -> str:
    return _ITEM_KEYS[kind]


def day_groups(days: str) -> tuple[str, ...]:
    return DAY_GROUPS if days == DAYS_ALL else (days,)


def kinds(kind: str) -> tuple[str, ...]:
    return KINDS if kind == KIND_ALL else (kind,)


def _hhmm(value: time) -> str:
    return f"{value.hour:02d}:{value.minute:02d}"


def _minutes(text: Any) -> int | None:
    try:
        hours, minutes = str(text).strip().split(":")[:2]
        value = int(hours) * 60 + int(minutes)
    except ValueError:
        return None
    return value if 0 <= value <= _DAY_MINUTES else None


def build_item(start: time, end: time, soc: int, power_kw: float) -> dict[str, Any]:
    """One slot as the schedule objects hold it."""
    return {
        "startTime": _hhmm(start),
        "endTime": _hhmm(end),
        "soc": int(soc),
        "power": round(float(power_kw), 1),
    }


def item_signature(item: Any) -> tuple[str, str, int, float] | None:
    """A slot item reduced to comparable values, or None if it is not one."""
    if not isinstance(item, dict):
        return None
    try:
        return (
            str(item["startTime"]),
            str(item["endTime"]),
            int(float(item["soc"])),
            round(float(item["power"]), 1),
        )
    except (KeyError, TypeError, ValueError):
        return None


def forced_signatures(schedule: Any, kind: str) -> list[tuple[str, str, int, float]]:
    """The `kind` slots of one schedule object, sorted, for comparing a write with
    its read-back."""
    if not isinstance(schedule, dict):
        return []
    out = [item_signature(item) for item in schedule.get(item_key(kind)) or ()]
    return sorted(sig for sig in out if sig is not None)


def _spans(start: int, end: int, label: str) -> list[tuple[int, int, str]]:
    """Minute ranges for a slot; one that runs past midnight becomes two."""
    if end > start:
        return [(start, end, label)]
    return [(start, _DAY_MINUTES, label), (0, end, label)]


def _taken(schedule: dict[str, Any]) -> list[tuple[int, int, str]]:
    """Everything already in one schedule object: bands and forced slots."""
    out: list[tuple[int, int, str]] = []
    for key in _BAND_KEYS:
        for raw in schedule.get(key) or ():
            slot = parse_slot("band", raw)
            if slot is not None:
                out += _spans(slot.start, slot.end, f"{key} {raw}")
    for kind in KINDS:
        for item in schedule.get(item_key(kind)) or ():
            sig = item_signature(item)
            if sig is None:
                continue
            start, end = _minutes(sig[0]), _minutes(sig[1])
            if start is not None and end is not None:
                out += _spans(start, end, f"{item_key(kind)} {sig[0]}-{sig[1]}")
    return out


def _schedules(mode: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Copies of the four schedule objects, ready to edit and send back.

    `activeWeek` goes back as the cube reported it (ints), as the web portal
    sends it."""
    out: dict[str, dict[str, Any]] = {}
    for key in SCHEDULE_KEYS:
        schedule = mode.get(key)
        if not isinstance(schedule, dict):
            raise ForcedSlotError(
                f"the cube did not report {key}, so it can't take forced slots "
                "(they need firmware V1.3.8 or later)"
            )
        schedule = copy.deepcopy(schedule)
        for kind in KINDS:
            schedule[item_key(kind)] = list(schedule.get(item_key(kind)) or [])
        out[key] = schedule
    return out


def _as_sent(schedules: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Forced slot items in the form the web portal sends them: SoC and power as
    strings (`{"startTime": "15:42", "endTime": "23:30", "soc": "30", "power": "3"}`),
    which the cloud accepted in the 14 Dec 2026 tests. Items that aren't slots are
    dropped."""
    for schedule in schedules.values():
        for kind in KINDS:
            items = []
            for item in schedule.get(item_key(kind)) or ():
                sig = item_signature(item)
                if sig is not None:
                    start, end, soc, power = sig
                    items.append(
                        {"startTime": start, "endTime": end, "soc": str(soc), "power": f"{power:g}"}
                    )
            schedule[item_key(kind)] = items
    return schedules


def add_slot(
    mode: dict[str, Any],
    *,
    kind: str,
    days: str,
    start: time,
    end: time,
    soc: int,
    power_kw: float,
) -> dict[str, dict[str, Any]]:
    """The four schedule objects with one slot added.

    The slot goes into the set the cube is using now (the clock-change set while
    `dayLightSavingTime` is on). Raises ForcedSlotError if the times are back to
    front, a value is out of range, or the slot overlaps anything already in the
    schedule for those days.
    """
    if kind not in KINDS:
        raise ForcedSlotError(f"unknown slot type {kind!r}")
    first, last = start.hour * 60 + start.minute, end.hour * 60 + end.minute
    if last <= first:
        raise ForcedSlotError(
            f"the slot must end after it starts on the same day ({_hhmm(start)}-{_hhmm(end)}); "
            "split a slot that runs past midnight into two"
        )
    if not MIN_SOC <= int(soc) <= MAX_SOC:
        raise ForcedSlotError(f"SoC must be {MIN_SOC}-{MAX_SOC} %, not {soc}")
    if not 0 < float(power_kw) <= MAX_POWER_KW:
        raise ForcedSlotError(f"power must be above 0 and at most {MAX_POWER_KW} kW, not {power_kw}")
    schedules = _schedules(mode)
    dst = bool(mode.get("dayLightSavingTime"))
    item = build_item(start, end, soc, power_kw)
    for group in day_groups(days):
        schedule = schedules[schedule_key(group, dst=dst)]
        clashes = sorted({
            label for lo, hi, label in _taken(schedule) if lo < last and first < hi
        })
        if clashes:
            raise ForcedSlotError(f"{_hhmm(start)}-{_hhmm(end)} overlaps {', '.join(clashes)}")
        items = schedule[item_key(kind)] + [item]
        schedule[item_key(kind)] = sorted(items, key=lambda i: str(i.get("startTime")))
    return _as_sent(schedules)


def clear_slots(mode: dict[str, Any], *, kind: str, days: str) -> dict[str, dict[str, Any]]:
    """The four schedule objects with the matching slots removed (both the standard
    and the clock-change set). Empty if there was nothing to remove, so clearing
    nothing writes nothing."""
    schedules = _schedules(mode)
    changed = False
    for one_kind in kinds(kind):
        for group in day_groups(days):
            for dst in (False, True):
                schedule = schedules[schedule_key(group, dst=dst)]
                if schedule[item_key(one_kind)]:
                    schedule[item_key(one_kind)] = []
                    changed = True
    return _as_sent(schedules) if changed else {}


_FLAT_KEYS = {
    ("weekdaySchedule", FORCED_CHARGE): "forcedChargeTimeList",
    ("weekendSchedule", FORCED_CHARGE): "forcedChargeTimeListNonWorkDay",
    ("weekdayScheduleDaylight", FORCED_CHARGE): "dayLightForcedChargeTimeList",
    ("weekendScheduleDaylight", FORCED_CHARGE): "dayLightForcedChargeTimeListNonWorkDay",
    ("weekdaySchedule", FORCED_DISCHARGE): "forcedDischargeTimeList",
    ("weekendSchedule", FORCED_DISCHARGE): "forcedDischargeTimeListNonWorkDay",
    ("weekdayScheduleDaylight", FORCED_DISCHARGE): "dayLightForcedDischargeTimeList",
    ("weekendScheduleDaylight", FORCED_DISCHARGE): "dayLightForcedDischargeTimeListNonWorkDay",
}


def flat_lists(schedules: dict[str, dict[str, Any]]) -> dict[str, list[str]]:
    """The flat forced lists matching `schedules`, in the cube's own string form
    (`"16:09_16:15_0|100|7.6"`). Used to keep the shim's baseline in step, since a
    revert copies the flat lists back."""
    out: dict[str, list[str]] = {}
    for (key, kind), flat in _FLAT_KEYS.items():
        if key not in schedules:
            continue
        out[flat] = [
            f"{start}_{end}_0|{soc}|{power:g}"
            for start, end, soc, power in forced_signatures(schedules[key], kind)
        ]
    return out


def mismatches(sent: dict[str, dict[str, Any]], readback: dict[str, Any]) -> list[str]:
    """Schedule objects whose forced slots the read-back doesn't match."""
    out: list[str] = []
    for key, schedule in sent.items():
        for kind in KINDS:
            want = forced_signatures(schedule, kind)
            got = forced_signatures(readback.get(key), kind)
            if want != got:
                out.append(f"{key}.{item_key(kind)}: requested={want} got={got}")
    return out
