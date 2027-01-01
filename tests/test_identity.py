"""Registry identities are interchangeable with the upstream integration's."""

from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryDisabler
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pod_point.const import (
    CONF_ACCOUNT_UID,
    CONF_POD_IDS,
    CONF_USE_LEGACY_API,
    DOMAIN,
)
from custom_components.pod_point.podpointclient.errors import APIError

from .const import MOCK_CONFIG

PPID = "PSL-123456"
OLD = f"{DOMAIN}_{PPID}"
NEW = f"{DOMAIN}_12234_{PPID}"
ACCOUNT_UID = "1a756c9b-dfac-4c2a-ba13-9cdcc2399366"
GET_PODS = "custom_components.pod_point.podpointclient.client.PodPointClient.async_get_all_pods"


def add_entry(hass, data=None, options=None) -> MockConfigEntry:
    """Add a config entry which has not been set up."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**MOCK_CONFIG, **(data or {})},
        options=options,
        entry_id="test",
    )
    entry.add_to_hass(hass)
    return entry


def add_entity(hass, entry, unique_id, object_id, platform="sensor", device=None):
    """Register an entity, as left by an earlier version."""
    return er.async_get(hass).async_get_or_create(
        platform,
        DOMAIN,
        unique_id,
        suggested_object_id=object_id,
        config_entry=entry,
        device_id=device and device.id,
    )


async def set_up(hass) -> None:
    """Set up the entry."""
    assert await hass.config_entries.async_setup("test")
    await hass.async_block_till_done()


def unique_ids(hass) -> set[str]:
    """Return every registered unique ID."""
    return {
        entity.unique_id
        for entity in er.async_entries_for_config_entry(er.async_get(hass), "test")
    }


@pytest.mark.asyncio
async def test_fork_identities_move_to_upstream_ones(hass, bypass_get_data):
    """Unique IDs change in place, leaving entity IDs and devices alone."""
    entry = add_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id="test", identifiers={(DOMAIN, PPID)}
    )
    expected = {
        add_entity(hass, entry, old, name, platform, device).id: new
        for old, new, name, platform in (
            (f"{OLD}_status", f"{NEW}_status", "my_status", "sensor"),
            (
                f"{OLD}_basic_charging_mode",
                f"{NEW}_basic_charge_mode",
                "my_mode",
                "select",
            ),
            (f"{OLD}_charge_now", f"{NEW}_charge_now", "my_boost", "switch"),
            (f"{DOMAIN}_test_account_balance", ACCOUNT_UID, "my_balance", "sensor"),
        )
    }
    other = add_entity(hass, entry, f"{DOMAIN}_PSL-1234567_status", "other_pod")
    registry = er.async_get(hass)
    entity_ids = {
        entity.id: entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, "test")
    }

    await set_up(hass)

    for entity in er.async_entries_for_config_entry(registry, "test"):
        if entity.id in expected:
            assert entity.unique_id == expected.pop(entity.id)
            assert entity.entity_id == entity_ids[entity.id]
            assert hass.states.get(entity.entity_id) is not None
    assert not expected
    assert registry.async_get(other.entity_id).unique_id == other.unique_id
    assert not any(unique_id.startswith(f"{OLD}_") for unique_id in unique_ids(hass))
    assert registry.async_get("sensor.my_status").device_id == device.id
    assert entry.data[CONF_POD_IDS] == {PPID: 12234}
    assert entry.data[CONF_ACCOUNT_UID] == ACCOUNT_UID

    # Nothing is left to change or look up
    before = unique_ids(hass)
    with patch(GET_PODS, side_effect=APIError(500, "x")):
        assert await hass.config_entries.async_reload("test")
        await hass.async_block_till_done()
    assert unique_ids(hass) == before


@pytest.mark.asyncio
async def test_upstream_identities_are_kept(hass, bypass_get_data):
    """Coming from upstream needs no lookup, and reuses its device."""
    entry = add_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id="test", identifiers={(DOMAIN, "123456789")}
    )
    status = add_entity(hass, entry, f"{NEW}_status", "status", device=device)
    balance = add_entity(hass, entry, ACCOUNT_UID, "balance")

    with patch(GET_PODS, side_effect=APIError(403, "x")):
        await set_up(hass)

    registry = er.async_get(hass)
    assert registry.async_get(status.entity_id).unique_id == f"{NEW}_status"
    assert registry.async_get(status.entity_id).device_id == device.id
    assert registry.async_get(balance.entity_id).unique_id == ACCOUNT_UID
    assert hass.states.get(status.entity_id) is not None
    assert (DOMAIN, PPID) in dr.async_get(hass).async_get(device.id).identifiers


@pytest.mark.asyncio
async def test_failed_lookup_keeps_old_identities_until_later(hass, bypass_get_data):
    """An entity is never duplicated because its pod ID could not be found."""
    entry = add_entry(hass)
    status = add_entity(hass, entry, f"{OLD}_status", "status")

    with patch(GET_PODS, side_effect=APIError(503, "x")):
        await set_up(hass)
    registry = er.async_get(hass)
    assert registry.async_get(status.entity_id).unique_id == f"{OLD}_status"
    assert f"{NEW}_status" not in unique_ids(hass)
    count = len(unique_ids(hass))

    assert await hass.config_entries.async_reload("test")
    await hass.async_block_till_done()
    assert registry.async_get(status.entity_id).unique_id == f"{NEW}_status"
    assert len(unique_ids(hass)) == count


@pytest.mark.asyncio
async def test_duplicates_from_trying_upstream_are_replaced(hass, bypass_get_data):
    """The original entity wins over one which upstream added beside it."""
    entry = add_entry(hass)
    original = add_entity(hass, entry, f"{OLD}_status", "status")
    duplicate = add_entity(hass, entry, f"{NEW}_status", "status")
    assert duplicate.entity_id == f"{original.entity_id}_2"

    await set_up(hass)

    registry = er.async_get(hass)
    assert registry.async_get(original.entity_id).unique_id == f"{NEW}_status"
    assert registry.async_get(duplicate.entity_id) is None


@pytest.mark.asyncio
async def test_entity_of_another_account_is_not_removed(hass, bypass_get_data):
    """A unique ID which another config entry uses is left alone."""
    entry = add_entry(hass)
    other_entry = MockConfigEntry(
        domain=DOMAIN, entry_id="other", disabled_by=ConfigEntryDisabler.USER
    )
    other_entry.add_to_hass(hass)
    original = add_entity(hass, entry, f"{OLD}_status", "status")
    other = add_entity(hass, other_entry, f"{NEW}_status", "other")

    await set_up(hass)

    registry = er.async_get(hass)
    assert registry.async_get(original.entity_id).unique_id == f"{OLD}_status"
    assert registry.async_get(other.entity_id) is not None


@pytest.mark.asyncio
async def test_legacy_charger_supplies_its_own_pod_id(hass, bypass_get_data):
    """A charger discovered through the legacy API needs no second request."""
    add_entry(hass, options={CONF_USE_LEGACY_API: True})
    with patch(
        "custom_components.pod_point.podpointclient.client.PodPointClient.async_get_charge_override",
        return_value=None,
    ):
        await set_up(hass)
    assert f"{NEW}_status" in unique_ids(hass)
