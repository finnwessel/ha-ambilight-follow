from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.ambilight_follow.const import DOMAIN


async def test_create_leader_and_add_a_lamp(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Ambilight Living Room"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]

    sub = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "light"), context={"source": "user"}
    )
    assert sub["type"] is FlowResultType.FORM
    sub = await hass.config_entries.subentries.async_configure(
        sub["flow_id"], {"name": "Shelf lamp", "entity_id": "light.shelf"}
    )
    assert sub["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert subentry.title == "Shelf lamp" and subentry.data == {"entity_id": "light.shelf"}
