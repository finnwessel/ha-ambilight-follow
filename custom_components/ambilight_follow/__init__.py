"""Ambilight Follow: a leader light that lamps can follow, one switch per lamp."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .hub import AmbilightHub

PLATFORMS = [Platform.LIGHT, Platform.SWITCH, Platform.BUTTON]

type AmbilightConfigEntry = ConfigEntry[AmbilightHub]


async def async_setup_entry(hass: HomeAssistant, entry: AmbilightConfigEntry) -> bool:
    hub = AmbilightHub(hass, entry)
    # The lamps' devices link to the main device by its registry id, so it must exist first.
    # The identifier is enough; name and manufacturer come with the entities' device info.
    hub.device_id = (
        dr.async_get(hass)
        .async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)})
        .id
    )
    entry.runtime_data = hub
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: AmbilightConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AmbilightConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
