from __future__ import annotations

from homeassistant.core import HomeAssistant

from .conftest import lamp

LEADER = "light.ambilight_test"
SW_SHELF = "switch.ambilight_test_shelf_lamp_follow"
SW_GOVEE = "switch.ambilight_test_govee_follow"


async def _setup(hass, entry) -> None:
    for e in ("light.shelf", "light.globe", "light.govee_ambilight"):
        lamp(hass, e)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _turn_on(hass, **data):
    await hass.services.async_call("light", "turn_on", {"entity_id": LEADER, **data}, blocking=True)


def targets(calls):
    return sorted(c.data["entity_id"] for c in calls)


async def test_entities_exist(hass: HomeAssistant, entry, calls):
    await _setup(hass, entry)
    for entity in (
        LEADER,
        SW_SHELF,
        SW_GOVEE,
        "switch.ambilight_test_globe_lamp_follow",
        "button.ambilight_test_everyone_follows",
    ):
        assert hass.states.get(entity) is not None, entity
    assert hass.states.get(SW_SHELF).state == "on"


async def test_colour_goes_to_every_follower(hass, entry, calls):
    await _setup(hass, entry)
    await _turn_on(hass, hs_color=(210, 80), brightness=120)
    assert targets(calls.on) == ["light.globe", "light.govee_ambilight", "light.shelf"]
    for c in calls.on:
        assert c.data["hs_color"] == [210, 80] and c.data["brightness"] == 120


async def test_colour_temperature_is_forwarded(hass, entry, calls):
    await _setup(hass, entry)
    await _turn_on(hass, color_temp_kelvin=2700)
    assert all(c.data["color_temp_kelvin"] == 2700 for c in calls.on) and len(calls.on) == 3


async def test_turn_off_reaches_followers(hass, entry, calls):
    await _setup(hass, entry)
    await hass.services.async_call("light", "turn_off", {"entity_id": LEADER}, blocking=True)
    assert targets(calls.off) == ["light.globe", "light.govee_ambilight", "light.shelf"]


async def test_lamp_that_does_not_follow_is_skipped(hass, entry, calls):
    await _setup(hass, entry)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    assert hass.states.get(SW_SHELF).state == "off"
    await _turn_on(hass, hs_color=(0, 100))
    assert targets(calls.on) == ["light.globe", "light.govee_ambilight"]


async def test_follow_all_takes_the_current_state_over(hass, entry, calls):
    await _setup(hass, entry)
    lamp(hass, "light.globe", hs=(120.0, 90.0), bri=150)
    lamp(hass, "light.govee_ambilight", hs=(120.0, 90.0), bri=150)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    calls.clear()
    await hass.services.async_call(
        "ambilight_follow", "follow_all", {"entity_id": LEADER}, blocking=True
    )
    assert hass.states.get(SW_SHELF).state == "on"
    assert targets(calls.on) == [
        "light.shelf"
    ]  # only the one that did not follow, with the others' state
    assert calls.on[0].data["hs_color"] == [120.0, 90.0] and calls.on[0].data["brightness"] == 150


async def test_follow_all_without_sync_only_flips_the_switches(hass, entry, calls):
    await _setup(hass, entry)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    calls.clear()
    await hass.services.async_call(
        "ambilight_follow", "follow_all", {"entity_id": LEADER, "sync": False}, blocking=True
    )
    assert hass.states.get(SW_SHELF).state == "on" and not calls.on


async def test_button_lets_everyone_follow(hass, entry, calls):
    await _setup(hass, entry)
    for sw in (SW_SHELF, SW_GOVEE):
        await hass.services.async_call("switch", "turn_off", {"entity_id": sw}, blocking=True)
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.ambilight_test_everyone_follows"}, blocking=True
    )
    assert hass.states.get(SW_SHELF).state == "on" and hass.states.get(SW_GOVEE).state == "on"


async def test_turning_a_lamp_back_on_syncs_it_to_the_others(hass, entry, calls):
    await _setup(hass, entry)
    lamp(hass, "light.globe", kelvin=3000, bri=90)
    lamp(hass, "light.govee_ambilight", kelvin=3000, bri=90)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    calls.clear()
    await hass.services.async_call("switch", "turn_on", {"entity_id": SW_SHELF}, blocking=True)
    assert targets(calls.on) == ["light.shelf"] and calls.on[0].data["color_temp_kelvin"] == 3000


async def test_leader_state_is_derived_from_followers(hass, entry, calls):
    await _setup(hass, entry)
    lamp(hass, "light.shelf", bri=100, hs=(10.0, 50.0))
    lamp(hass, "light.globe", bri=200, hs=(10.0, 50.0))
    lamp(hass, "light.govee_ambilight", bri=150, hs=(10.0, 50.0))
    await hass.async_block_till_done()
    state = hass.states.get(LEADER)
    assert state.state == "on" and state.attributes["brightness"] == 150
    assert tuple(state.attributes["hs_color"]) == (10.0, 50.0)
    for e in ("light.shelf", "light.globe", "light.govee_ambilight"):
        lamp(hass, e, on=False)
    await hass.async_block_till_done()
    assert hass.states.get(LEADER).state == "off"


async def test_a_lamp_that_does_not_follow_does_not_shape_the_leader_state(hass, entry, calls):
    await _setup(hass, entry)
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    lamp(hass, "light.shelf", on=True, bri=10, hs=(200.0, 100.0))
    lamp(hass, "light.globe", bri=220, hs=(30.0, 40.0))
    lamp(hass, "light.govee_ambilight", bri=220, hs=(30.0, 40.0))
    await hass.async_block_till_done()
    assert hass.states.get(LEADER).attributes["brightness"] == 220


async def test_follow_state_is_restored_after_a_restart(hass, entry, calls):
    from homeassistant.core import State
    from pytest_homeassistant_custom_component.common import mock_restore_cache

    mock_restore_cache(hass, [State(SW_GOVEE, "off")])
    await _setup(hass, entry)
    assert hass.states.get(SW_GOVEE).state == "off"
    await _turn_on(hass, hs_color=(0, 100))
    assert "light.govee_ambilight" not in targets(calls.on)


async def test_leader_lists_the_lamps_that_follow(hass, entry, calls):
    """Like a light group, so e.g. Room Night Light switches and remembers each lamp."""
    await _setup(hass, entry)
    assert hass.states.get(LEADER).attributes["entity_id"] == [
        "light.shelf",
        "light.globe",
        "light.govee_ambilight",
    ]
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    assert hass.states.get(LEADER).attributes["entity_id"] == [
        "light.globe",
        "light.govee_ambilight",
    ]


async def test_transition_reaches_the_lamps(hass, entry, calls):
    await _setup(hass, entry)
    await _turn_on(hass, brightness=80, transition=30)
    assert len(calls.on) == 3 and all(c.data["transition"] == 30 for c in calls.on)
    await hass.services.async_call(
        "light", "turn_off", {"entity_id": LEADER, "transition": 2}, blocking=True
    )
    assert len(calls.off) == 3 and all(c.data["transition"] == 2 for c in calls.off)


async def test_kelvin_range_is_what_every_lamp_can_show(hass, entry, calls):
    """Largest minimum, smallest maximum; a nonsense minimum (15 K) does not widen it."""
    await _setup(hass, entry)
    lamp(hass, "light.shelf", kelvin_range=(2237, 6535))
    lamp(hass, "light.globe", kelvin_range=(2237, 6535))
    lamp(hass, "light.govee_ambilight", kelvin_range=(15, 6535))
    await hass.async_block_till_done()
    attrs = hass.states.get(LEADER).attributes
    assert (attrs["min_color_temp_kelvin"], attrs["max_color_temp_kelvin"]) == (2237, 6535)


async def test_kelvin_range_ignores_lamps_that_do_not_follow(hass, entry, calls):
    await _setup(hass, entry)
    lamp(hass, "light.shelf", kelvin_range=(2700, 4000))
    lamp(hass, "light.globe", kelvin_range=(2000, 6500))
    await hass.services.async_call("switch", "turn_off", {"entity_id": SW_SHELF}, blocking=True)
    await hass.async_block_till_done()
    attrs = hass.states.get(LEADER).attributes
    assert (attrs["min_color_temp_kelvin"], attrs["max_color_temp_kelvin"]) == (2000, 6500)


async def test_kelvin_range_falls_back_without_reports_or_overlap(hass, entry, calls):
    await _setup(hass, entry)  # the lamps report no range
    attrs = hass.states.get(LEADER).attributes
    assert (attrs["min_color_temp_kelvin"], attrs["max_color_temp_kelvin"]) == (1000, 10000)
    lamp(hass, "light.shelf", kelvin_range=(2000, 2700))
    lamp(hass, "light.globe", kelvin_range=(4000, 6500))
    await hass.async_block_till_done()
    attrs = hass.states.get(LEADER).attributes
    assert (attrs["min_color_temp_kelvin"], attrs["max_color_temp_kelvin"]) == (1000, 10000)


async def test_lamp_devices_hang_off_the_main_device(hass, entry, calls):
    from homeassistant.helpers import device_registry as dr

    await _setup(hass, entry)
    devices = {
        ident: d
        for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        for _, ident in d.identifiers
    }
    main, lamp_device = devices[entry.entry_id], devices[f"{entry.entry_id}_s1"]
    assert lamp_device.via_device_id == main.id
    assert (main.name, main.manufacturer) == (entry.title, "Ambilight Follow")
