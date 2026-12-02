"""Devices: one per appliance, removable by the user once the appliance has left the account."""

from frigidaire.testing import DEHUMIDIFIER, LEGACY_AC
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "frigidaire"


async def remove_device(hass: HomeAssistant, hass_ws_client, device_id: str, entry_id: str) -> bool:
    """What the delete button on the device page does; True when the device was removed."""
    assert await async_setup_component(hass, "config", {})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "config/device_registry/remove_config_entry", "config_entry_id": entry_id, "device_id": device_id}
    )
    response = await client.receive_json()
    return response["success"]


def device_for(hass: HomeAssistant, entry_id: str, appliance_id: str) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, appliance_id), entry_id)
    assert device is not None
    return device


async def test_a_device_on_the_account_cannot_be_removed(hass: HomeAssistant, setup_entry, hass_ws_client) -> None:
    entry, _stub = await setup_entry([LEGACY_AC])

    assert not await remove_device(
        hass, hass_ws_client, device_for(hass, entry.entry_id, "AC-LEGACY-1").id, entry.entry_id
    )
    assert dr.async_get(hass).async_get_device_by_identifier((DOMAIN, "AC-LEGACY-1"), entry.entry_id) is not None


async def test_a_device_gone_from_the_account_can_be_removed_and_comes_back_if_it_returns(
    hass: HomeAssistant, setup_entry, poll, hass_ws_client
) -> None:
    entry, stub = await setup_entry([LEGACY_AC, DEHUMIDIFIER])
    device_id = device_for(hass, entry.entry_id, "DH-1").id

    stub.records.pop("DH-1")
    await poll()
    assert await remove_device(hass, hass_ws_client, device_id, entry.entry_id)
    assert dr.async_get(hass).async_get(device_id) is None
    assert er.async_get(hass).async_get_entity_id("humidifier", DOMAIN, "DH-1") is None

    # The appliance is back: it gets a device and entities again, without a reload.
    stub.records["DH-1"] = DEHUMIDIFIER
    await poll()
    assert er.async_get(hass).async_get_entity_id("humidifier", DOMAIN, "DH-1") is not None
    assert hass.states.get("humidifier.basement_dehumidifier") is not None


async def test_a_device_of_an_unloaded_entry_can_be_removed(
    hass: HomeAssistant, setup_entry, settle, hass_ws_client
) -> None:
    entry, _stub = await setup_entry([LEGACY_AC])
    device_id = device_for(hass, entry.entry_id, "AC-LEGACY-1").id
    await hass.config_entries.async_unload(entry.entry_id)
    await settle()

    assert await remove_device(hass, hass_ws_client, device_id, entry.entry_id)
