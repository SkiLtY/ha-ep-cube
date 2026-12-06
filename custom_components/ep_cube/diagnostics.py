"""Diagnostics download (device page -> Download diagnostics).

Added for issue #27: new firmware can put slot types in `getSwitchMode` that the
integration does not know about, and the integration's schedule rewrite would
drop them. This file hands the raw payload to the person reporting it, with
credentials and serial numbers removed, plus the list of keys the integration
would NOT write back, so a bug report shows exactly what is missing.

Read-only: it makes one `getSwitchMode` GET, the same call the integration polls.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import IntegrationNotFound, async_get_integration

from .api import FORCED_SLOT_KEYS, EPCubeError, build_switch_mode_payload
from .const import (
    CONF_BEARER_TOKEN,
    CONF_DEV_ID,
    CONF_PASSWORD,
    CONF_SG_SN,
    CONF_USERNAME,
    DOMAIN,
)
from .tou_schedule import parse_schedule, period_rows

# Config-entry fields that identify the user or the cube.
_REDACT_ENTRY = {CONF_USERNAME, CONF_PASSWORD, CONF_BEARER_TOKEN, CONF_DEV_ID, CONF_SG_SN}

# Keys of a cloud payload that identify the user or the cube. New firmware can add
# fields, so a key that looks like a credential or a serial is removed as well.
_REDACT_PAYLOAD = {"devId", "sgSn", "sn", "token", "password", "email", "username"}
_REDACT_WORDS = ("token", "password", "email", "serial")

# getSwitchMode keys the integration reads or writes back, besides the ones the
# payload builder always sends. Anything else is a key it would drop on a write.
_KNOWN_EXTRA = {"dynamicChargePrice", "dynamicDischargePrice", *FORCED_SLOT_KEYS}
# Read-only status the cloud sends that is not meant to be written back.
_READ_ONLY = {"devId", "existsSg", "evChargerReserveSoc"}


def _looks_sensitive(key: str) -> bool:
    lowered = key.lower()
    return key in _REDACT_PAYLOAD or any(word in lowered for word in _REDACT_WORDS)


def _redact_payload(payload: Any) -> Any:
    """Remove identifying values from a cloud payload, at any depth."""
    if isinstance(payload, dict):
        return {
            key: "**REDACTED**" if _looks_sensitive(str(key)) else _redact_payload(value)
            for key, value in payload.items()
        }
    if isinstance(payload, list):
        return [_redact_payload(item) for item in payload]
    return payload


def _written_keys() -> set[str]:
    """Every key the integration puts in a switchMode write."""
    return set(build_switch_mode_payload("0", work_status="1")) | _KNOWN_EXTRA


def keys_not_written_back(raw: dict[str, Any]) -> list[str]:
    """Keys in a getSwitchMode read that a rewrite from it would not send."""
    return sorted(set(raw) - _written_keys() - _READ_ONLY)


async def _version(hass: HomeAssistant) -> str | None:
    """The installed version, from Home Assistant's loader (no file read in the loop)."""
    try:
        integration = await async_get_integration(hass, DOMAIN)
    except IntegrationNotFound:
        return None
    return str(integration.version) if integration.version else None


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics for one EP Cube config entry."""
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    client = data.get("client")
    shim = data.get("shim")

    result: dict[str, Any] = {
        "integration_version": await _version(hass),
        "entry": {
            "data": async_redact_data(dict(entry.data), _REDACT_ENTRY),
            "options": dict(entry.options),
        },
    }

    raw: dict[str, Any] | None = None
    if client is not None:
        try:
            raw = await client.get_switch_mode()
        except EPCubeError as err:
            result["get_switch_mode_error"] = str(err)
    if isinstance(raw, dict):
        result["get_switch_mode"] = _redact_payload(raw)
        result["keys_not_written_back"] = keys_not_written_back(raw)
        schedule = parse_schedule(raw)
        result["parsed_tou_periods"] = period_rows(schedule) if schedule else None

    baseline = getattr(shim, "_baseline", None)
    if isinstance(baseline, dict):
        result["shim_baseline"] = _redact_payload(baseline)
    return result
