"""Registry identities shared with the upstream Pod Point integration.

Upstream keys each entity by ``pod_point_<pod id>_<PPID>`` and the account balance
by the account's UID. Earlier betas of this fork dropped the pod ID, which left
every entity orphaned for anyone moving to upstream. The Home API does not supply
the pod ID, so it is looked up once and then kept in the config entry.
"""

import logging
import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import CONF_ACCOUNT_UID, CONF_POD_IDS, DOMAIN
from .coordinator import PodPointDataUpdateCoordinator
from .podpointclient.domain import ChargerSource
from .podpointclient.errors import APIError

_LOGGER: logging.Logger = logging.getLogger(__package__)

_UPSTREAM_UNIQUE_ID = re.compile(rf"^{DOMAIN}_(\d+)_([^_]+)(?:_.*)?$")
_RENAMED_SUFFIXES = {"_basic_charging_mode": "_basic_charge_mode"}


async def async_prepare_identities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: PodPointDataUpdateCoordinator,
) -> None:
    """Settle the unique IDs for this session, and move the registry onto them.

    Must run before any entity is created. A charger whose pod ID cannot be found
    keeps its PPID-only IDs until a later startup finds it.
    """
    await _async_resolve_identities(hass, entry, coordinator)
    _async_migrate_entities(hass, entry, coordinator)


async def _async_resolve_identities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: PodPointDataUpdateCoordinator,
) -> None:
    """Find pod IDs and the account UID, remembering them in the config entry."""
    registered: dict[str, int] = {}
    for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        if match := _UPSTREAM_UNIQUE_ID.fullmatch(entity.unique_id):
            registered.setdefault(match[2], int(match[1]))

    pod_ids: dict[str, int] = {**registered, **entry.data.get(CONF_POD_IDS, {})}
    for charger in coordinator.data:
        if charger.source is ChargerSource.LEGACY and charger.raw.id is not None:
            pod_ids.setdefault(charger.ppid, charger.raw.id)

    if any(charger.ppid not in pod_ids for charger in coordinator.data):
        try:
            pods = await coordinator.api.async_get_all_pods()
        except APIError as err:
            _LOGGER.debug("Unable to look up pod IDs (%s)", type(err).__name__)
        else:
            for pod in pods:
                if pod.ppid and pod.id is not None:
                    pod_ids.setdefault(pod.ppid, pod.id)

    account = getattr(coordinator.user, "account", None)
    account_uid = entry.data.get(CONF_ACCOUNT_UID) or getattr(account, "uid", None)

    coordinator.pod_ids = pod_ids
    coordinator.account_uid = account_uid

    data = {**entry.data}
    if pod_ids:
        data[CONF_POD_IDS] = pod_ids
    if account_uid:
        data[CONF_ACCOUNT_UID] = account_uid
    if data != entry.data:
        hass.config_entries.async_update_entry(entry, data=data)


def _new_unique_id(
    unique_id: str, entry: ConfigEntry, coordinator: PodPointDataUpdateCoordinator
) -> str:
    """Return the unique ID which an entity registered as ``unique_id`` now has."""
    if unique_id == f"{DOMAIN}_{entry.entry_id}_account_balance":
        return coordinator.account_uid or unique_id

    for charger in coordinator.data:
        old_prefix = f"{DOMAIN}_{charger.ppid}"
        if unique_id != old_prefix and not unique_id.startswith(f"{old_prefix}_"):
            continue
        suffix = unique_id.removeprefix(old_prefix)
        suffix = _RENAMED_SUFFIXES.get(suffix, suffix)
        return f"{coordinator.charger_unique_id(charger.ppid)}{suffix}"
    return unique_id


@callback
def _async_migrate_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: PodPointDataUpdateCoordinator,
) -> None:
    """Rename unique IDs in place, so entity IDs, settings and history are kept."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if match := _UPSTREAM_UNIQUE_ID.fullmatch(entity.unique_id):
            _async_identify_device(hass, entity.device_id, match[2])

        new_unique_id = _new_unique_id(entity.unique_id, entry, coordinator)
        if new_unique_id == entity.unique_id:
            continue

        duplicate_id = registry.async_get_entity_id(
            entity.domain, entity.platform, new_unique_id
        )
        if duplicate_id is not None:
            duplicate = registry.async_get(duplicate_id)
            if duplicate is None or duplicate.config_entry_id != entry.entry_id:
                _LOGGER.warning(
                    "Unable to migrate %s because its unique ID is used by %s",
                    entity.entity_id,
                    duplicate_id,
                )
                continue
            # Created by trying upstream before this migration existed. The older
            # entity is the one which dashboards and history refer to.
            _LOGGER.info(
                "Removing %s, which duplicates %s", duplicate_id, entity.entity_id
            )
            registry.async_remove(duplicate_id)

        registry.async_update_entity(entity.entity_id, new_unique_id=new_unique_id)


@callback
def _async_identify_device(
    hass: HomeAssistant, device_id: str | None, ppid: str
) -> None:
    """Let a device which upstream registered by serial number be found by PPID."""
    registry = dr.async_get(hass)
    identifier = (DOMAIN, ppid)
    if (
        device_id is None
        or (device := registry.async_get(device_id)) is None
        or identifier in device.identifiers
        or registry.async_get_device(identifiers={identifier}) is not None
    ):
        return
    registry.async_update_device(
        device.id, new_identifiers={*device.identifiers, identifier}
    )
