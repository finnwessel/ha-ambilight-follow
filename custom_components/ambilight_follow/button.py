"""A button that lets every lamp follow again."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AmbilightConfigEntry
from .light import device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AmbilightConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FollowAllButton(entry.runtime_data)])


class FollowAllButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "follow_all"

    def __init__(self, hub) -> None:
        self._hub = hub
        self._attr_unique_id = f"{hub.entry.entry_id}_follow_all"
        self._attr_device_info = device_info(hub)

    async def async_press(self) -> None:
        await self._hub.async_follow_all()
