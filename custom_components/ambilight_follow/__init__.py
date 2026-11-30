"""Ambilight Follow: a leader light that lamps can follow, one switch per lamp."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .hub import AmbilightHub

PLATFORMS = [Platform.LIGHT, Platform.SWITCH, Platform.BUTTON]

type AmbilightConfigEntry = ConfigEntry[AmbilightHub]


async def async_setup_entry(hass: HomeAssistant, entry: AmbilightConfigEntry) -> bool:
    entry.runtime_data = AmbilightHub(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def _reload(hass: HomeAssistant, entry: AmbilightConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: AmbilightConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
