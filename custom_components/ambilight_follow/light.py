"""The leader light: a command to it goes to every lamp that follows."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ATTR_TRANSITION,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    async_get_current_platform,
)
from homeassistant.helpers.event import async_track_state_change_event

from . import AmbilightConfigEntry
from .const import DOMAIN
from .hub import AmbilightHub, Command


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AmbilightConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([AmbilightLeader(entry.runtime_data)])
    async_get_current_platform().async_register_entity_service(
        "follow_all", {vol.Optional("sync", default=True): cv.boolean}, "async_follow_all"
    )


def device_info(hub: AmbilightHub) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, hub.entry.entry_id)},
        name=hub.entry.title,
        manufacturer="Ambilight Follow",
    )


class AmbilightLeader(LightEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.COLOR_TEMP, ColorMode.HS}
    _attr_supported_features = LightEntityFeature.TRANSITION

    def __init__(self, hub: AmbilightHub) -> None:
        self._hub = hub
        self._attr_unique_id = f"{hub.entry.entry_id}_leader"
        self._attr_device_info = device_info(hub)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._hub.async_add_listener(self._changed))
        ids = self._hub.watched_entities()
        if ids:
            self.async_on_remove(async_track_state_change_event(self.hass, ids, self._changed))

    @callback
    def _changed(self, *_: Any) -> None:
        self.async_write_ha_state()

    @property
    def _state(self):
        return self._hub.leader_state()

    @property
    def available(self) -> bool:
        return self._state is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The lamps that follow, like the members of a light group."""
        return {ATTR_ENTITY_ID: [f.entity for f in self._hub.following()]}

    @property
    def min_color_temp_kelvin(self) -> int:
        return self._hub.kelvin_range()[0]

    @property
    def max_color_temp_kelvin(self) -> int:
        return self._hub.kelvin_range()[1]

    @property
    def is_on(self) -> bool | None:
        state = self._state
        return None if state is None else state.on

    @property
    def brightness(self) -> int | None:
        state = self._state
        return state.brightness if state and state.on else None

    @property
    def color_mode(self) -> ColorMode:
        state = self._state
        return ColorMode.COLOR_TEMP if state and state.kelvin else ColorMode.HS

    @property
    def hs_color(self) -> tuple[float, float] | None:
        state = self._state
        return state.hs if state and state.on else None

    @property
    def color_temp_kelvin(self) -> int | None:
        state = self._state
        return state.kelvin if state and state.on else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._hub.async_command(
            Command(
                True,
                kwargs.get(ATTR_BRIGHTNESS),
                tuple(kwargs[ATTR_HS_COLOR]) if ATTR_HS_COLOR in kwargs else None,
                kwargs.get(ATTR_COLOR_TEMP_KELVIN),
                kwargs.get(ATTR_TRANSITION),
            )
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._hub.async_command(Command(False, transition=kwargs.get(ATTR_TRANSITION)))

    async def async_follow_all(self, sync: bool = True) -> None:
        await self._hub.async_follow_all(sync)
