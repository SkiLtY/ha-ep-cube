"""Diagnostics download: raw getSwitchMode with identifiers removed, and the keys a
schedule rewrite would drop (issue #27)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.ep_cube.api import EPCubeError, payload_from_switch_mode_read
from custom_components.ep_cube.const import DOMAIN
from custom_components.ep_cube.diagnostics import (
    async_get_config_entry_diagnostics,
    keys_not_written_back,
)


def _entry():
    return SimpleNamespace(
        entry_id="abc",
        data={
            "username": "me@example.com",
            "password": "hunter2",
            "bearer_token": "tok",
            "dev_id": "5613",
            "sg_sn": "100100007001257120126",
            "base_url": "https://monitoring-eu.epcube.com",
        },
        options={"force_charge_mode": "backup"},
    )


@pytest.fixture(autouse=True)
def _loader():
    """The version comes from Home Assistant's loader, not a file read in the loop."""
    with patch(
        "custom_components.ep_cube.diagnostics.async_get_integration",
        AsyncMock(return_value=SimpleNamespace(version="9.9.9")),
    ) as loader:
        yield loader


def _hass(client, shim=None):
    hass = MagicMock()
    hass.data = {DOMAIN: {"abc": {"client": client, "shim": shim}}}
    return hass


class TestKeysNotWrittenBack:
    def test_canonical_payload_loses_nothing(self, get_switch_mode):
        assert keys_not_written_back(get_switch_mode) == []

    def test_unknown_slot_key_is_listed(self, get_switch_mode):
        raw = {**get_switch_mode, "forceDischargeTimeList": ["22:30_23:30_0.00"]}
        assert keys_not_written_back(raw) == ["forceDischargeTimeList"]

    def test_matches_what_a_rewrite_really_drops(self, get_switch_mode):
        raw = {**get_switch_mode, "forceDischargeTimeList": ["22:30_23:30_0.00"]}
        written = payload_from_switch_mode_read("5613", raw)
        assert "forceDischargeTimeList" not in written
        assert keys_not_written_back(raw) == ["forceDischargeTimeList"]


class TestDiagnostics:
    @pytest.mark.asyncio
    async def test_version_comes_from_the_loader(self, get_switch_mode):
        client = MagicMock()
        client.get_switch_mode = AsyncMock(return_value=get_switch_mode)
        result = await async_get_config_entry_diagnostics(_hass(client), _entry())
        assert result["integration_version"] == "9.9.9"

    @pytest.mark.asyncio
    async def test_unknown_integration_gives_no_version(self, get_switch_mode, _loader):
        from homeassistant.loader import IntegrationNotFound

        _loader.side_effect = IntegrationNotFound(DOMAIN)
        client = MagicMock()
        client.get_switch_mode = AsyncMock(return_value=get_switch_mode)
        result = await async_get_config_entry_diagnostics(_hass(client), _entry())
        assert result["integration_version"] is None

    @pytest.mark.asyncio
    async def test_redacts_credentials_and_serials(self, get_switch_mode):
        client = MagicMock()
        client.get_switch_mode = AsyncMock(
            return_value={**get_switch_mode, "devId": "5613", "ownerEmail": "me@example.com"}
        )
        result = await async_get_config_entry_diagnostics(_hass(client), _entry())

        data = result["entry"]["data"]
        for key in ("username", "password", "bearer_token", "dev_id", "sg_sn"):
            assert data[key] == "**REDACTED**"
        assert data["base_url"] == "https://monitoring-eu.epcube.com"
        assert result["get_switch_mode"]["devId"] == "**REDACTED**"
        assert result["get_switch_mode"]["ownerEmail"] == "**REDACTED**"
        text = repr(result)
        for secret in ("hunter2", "me@example.com", "100100007001257120126"):
            assert secret not in text

    @pytest.mark.asyncio
    async def test_keeps_unknown_slot_verbatim_and_names_it(self, get_switch_mode):
        slot = {"forceDischargeTimeList": ["22:30_23:30_0.00"]}
        client = MagicMock()
        client.get_switch_mode = AsyncMock(return_value={**get_switch_mode, **slot})
        result = await async_get_config_entry_diagnostics(_hass(client), _entry())

        assert result["get_switch_mode"]["forceDischargeTimeList"] == ["22:30_23:30_0.00"]
        assert result["keys_not_written_back"] == ["forceDischargeTimeList"]
        assert result["parsed_tou_periods"] is not None

    @pytest.mark.asyncio
    async def test_cloud_error_is_reported_not_raised(self):
        client = MagicMock()
        client.get_switch_mode = AsyncMock(side_effect=EPCubeError("boom"))
        result = await async_get_config_entry_diagnostics(_hass(client), _entry())

        assert result["get_switch_mode_error"] == "boom"
        assert "get_switch_mode" not in result

    @pytest.mark.asyncio
    async def test_includes_shim_baseline_redacted(self, get_switch_mode):
        client = MagicMock()
        client.get_switch_mode = AsyncMock(return_value=dict(get_switch_mode))
        shim = SimpleNamespace(_baseline={**get_switch_mode, "devId": "5613"})
        result = await async_get_config_entry_diagnostics(_hass(client, shim), _entry())

        assert result["shim_baseline"]["devId"] == "**REDACTED**"

    @pytest.mark.asyncio
    async def test_entry_not_loaded_still_returns_entry_info(self):
        hass = MagicMock()
        hass.data = {}
        result = await async_get_config_entry_diagnostics(hass, _entry())

        assert result["entry"]["options"] == {"force_charge_mode": "backup"}
        assert "get_switch_mode" not in result
