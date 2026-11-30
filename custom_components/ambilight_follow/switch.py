"""One switch per lamp: does it follow the leader?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import AmbilightConfigEntry
from .const import DOMAIN
from .hub import AmbilightHub, Follower


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AmbilightConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    hub = entry.runtime_data
    for follower in hub.followers.values():
        async_add_entities([FollowSwitch(hub, follower)], config_subentry_id=follower.subentry_id)


class FollowSwitch(SwitchEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "follow"
    _attr_should_poll = False

    def __init__(self, hub: AmbilightHub, follower: Follower) -> None:
        self._hub, self._follower = hub, follower
        self._attr_unique_id = f"{hub.entry.entry_id}_{follower.subentry_id}_follow"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{hub.entry.entry_id}_{follower.subentry_id}")},
            name=f"{hub.entry.title} {follower.name}",
            via_device=(DOMAIN, hub.entry.entry_id),
        )

    async def async_added_to_hass(self) -> None:
        if (last := await self.async_get_last_state()) is not None:
            self._hub.restore_follow(self._follower.subentry_id, last.state != STATE_OFF)
        self.async_on_remove(self._hub.async_add_listener(self._changed))

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def is_on(self) -> bool:
        return self._hub.is_following(self._follower.subentry_id)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._hub.async_set_follow(self._follower.subentry_id, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._hub.async_set_follow(self._follower.subentry_id, False)
