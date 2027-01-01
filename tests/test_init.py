"""Test pod_point setup process."""

import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components import pod_point
from custom_components.pod_point import (
    PodPointDataUpdateCoordinator,
    async_reload_entry,
)
from custom_components.pod_point.const import DOMAIN
from custom_components.pod_point.podpointclient import client
from custom_components.pod_point.podpointclient.errors import ApiConnectionError

from .const import MOCK_CONFIG


# We can pass fixtures as defined in conftest.py to tell pytest to use the fixture
# for a given test. We can also leverage fixtures and mocks that are available in
# Home Assistant using the pytest_homeassistant_custom_component plugin.
# Assertions allow you to verify that the return value of whatever is on the left
# side of the assertion matches with the right side.
@pytest.mark.asyncio
async def test_setup_unload_and_reload_entry(hass, bypass_get_data):
    """Test entry setup and unload."""
    # Create a mock entry so we don't have to go through config flow
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    # Set up the entry and assert that the values set during setup are where we expect
    # them to be. Because we have patched the BlueprintDataUpdateCoordinator.async_get_data
    # call, no code from custom_components/integration_blueprint/api.py actually runs.

    await hass.config_entries.async_setup(config_entry.entry_id)
    assert isinstance(config_entry.runtime_data, PodPointDataUpdateCoordinator)

    # Reload the entry and assert that the data from above is still there
    assert await async_reload_entry(hass, config_entry) is None
    assert isinstance(config_entry.runtime_data, PodPointDataUpdateCoordinator)

    # Unload the entry and verify that the data has been removed
    assert await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.asyncio
async def test_cached_optional_data_preserves_entity_discovery(hass, bypass_get_data):
    """Fast refreshes retain entities discovered from the startup slow data."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)
    preferences = SimpleNamespace(max_price=0.15)
    wallet = SimpleNamespace(rewards={}, allowance={}, payments={})
    with (
        patch(
            "custom_components.pod_point.podpointclient.client.PodPointClient.async_get_smart_charging_preferences",
            return_value=preferences,
        ) as get_preferences,
        patch(
            "custom_components.pod_point.podpointclient.client.PodPointClient.async_get_reward_wallet",
            return_value=wallet,
        ) as get_wallet,
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        before = {
            entry.unique_id
            for entry in registry.entities.values()
            if entry.config_entry_id == config_entry.entry_id
        }

        await config_entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        after = {
            entry.unique_id
            for entry in registry.entities.values()
            if entry.config_entry_id == config_entry.entry_id
        }

    assert after == before
    assert any("smart_charging_max_price" in unique_id for unique_id in after)
    assert any("reward_points" in unique_id for unique_id in after)
    get_preferences.assert_awaited_once()
    get_wallet.assert_awaited_once()


@pytest.mark.asyncio
async def test_setup_entry_auth_error(hass, error_on_get_data):
    """Test an authentication failure starts reauthentication."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    assert not await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert len(hass.config_entries.flow.async_progress()) == 1


@pytest.mark.asyncio
async def test_setup_entry_connection_error(hass, bypass_get_data):
    """Test a transient API connection failure schedules a setup retry."""
    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG, entry_id="test")
    config_entry.add_to_hass(hass)

    with patch(
        "custom_components.pod_point.podpointclient.client.PodPointClient.async_get_user",
        side_effect=ApiConnectionError("connection failed"),
    ):
        assert not await hass.config_entries.async_setup(config_entry.entry_id)

    assert config_entry.state is ConfigEntryState.SETUP_RETRY


def test_bundled_client_is_used():
    """Upstream's client, which has the same module name, cannot replace ours."""
    package = Path(pod_point.__file__).parent
    for path in package.glob("*.py"):
        assert not re.search(
            r"^\s*(from|import) podpointclient", path.read_text("utf-8"), re.MULTILINE
        ), path.name
    assert Path(client.__file__).is_relative_to(package)
    manifest = json.loads((package / "manifest.json").read_text("utf-8"))
    assert not any("podpoint" in item for item in manifest["requirements"])
