from __future__ import annotations

from types import SimpleNamespace

import pytest
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import Event, HomeAssistant, callback
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ambilight_follow.const import CONF_ENTITY, DOMAIN


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    yield


def lamp(
    hass: HomeAssistant, entity_id: str, on=True, bri=200, hs=None, kelvin=None, kelvin_range=None
) -> None:
    attrs = {"supported_color_modes": ["color_temp", "hs"]}
    if kelvin_range:
        attrs.update(min_color_temp_kelvin=kelvin_range[0], max_color_temp_kelvin=kelvin_range[1])
    if on:
        attrs["brightness"] = bri
        if kelvin:
            attrs.update(color_mode="color_temp", color_temp_kelvin=kelvin)
        else:
            attrs.update(color_mode="hs", hs_color=hs or (30.0, 60.0))
    hass.states.async_set(entity_id, "on" if on else "off", attrs)


class Calls:
    """Records the light service calls the integration makes (not the ones aimed at the leader)."""

    def __init__(self, hass: HomeAssistant, leader: str = "light.ambilight_test") -> None:
        self._events: list = []
        self._leader = leader
        hass.bus.async_listen("call_service", self._record)

    @callback
    def _record(self, event: Event) -> None:
        # A callback runs in the event loop at once; a plain function would run in
        # an executor thread and might record the call only after the assertion.
        self._events.append(event)

    def _of(self, service: str):
        return [
            SimpleNamespace(data=e.data["service_data"])
            for e in self._events
            if e.data["domain"] == "light"
            and e.data["service"] == service
            and e.data["service_data"].get("entity_id") != self._leader
        ]

    @property
    def on(self):
        return self._of("turn_on")

    @property
    def off(self):
        return self._of("turn_off")

    def clear(self) -> None:
        self._events.clear()


@pytest.fixture
def calls(hass: HomeAssistant):
    return Calls(hass)


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ambilight Test",
        data={},
        subentries_data=[
            ConfigSubentryData(
                data={CONF_ENTITY: "light.shelf"},
                subentry_id="s1",
                subentry_type="light",
                title="Shelf lamp",
                unique_id=None,
            ),
            ConfigSubentryData(
                data={CONF_ENTITY: "light.globe"},
                subentry_id="s2",
                subentry_type="light",
                title="Globe lamp",
                unique_id=None,
            ),
            ConfigSubentryData(
                data={CONF_ENTITY: "light.govee_ambilight"},
                subentry_id="s3",
                subentry_type="light",
                title="Govee",
                unique_id=None,
            ),
        ],
    )
    entry.add_to_hass(hass)
    return entry
