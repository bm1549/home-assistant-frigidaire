"""Connectivity binary sensor derived from the appliance record's connectionState."""

import copy

import frigidaire
import pytest
from frigidaire.testing import LEGACY_AC, TELICA_AC, with_reported
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


def connectivity_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("binary_sensor", "frigidaire", "AC-LEGACY-1_connectivity")
    assert entity_id is not None
    return entity_id


async def test_connected_appliance_reports_on_with_state_attribute(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([LEGACY_AC])

    state = hass.states.get(connectivity_id(hass))
    assert state.state == "on"
    assert state.attributes["connection_state"] == "CONNECTED"


async def test_disconnected_appliance_reports_off(hass: HomeAssistant, setup_entry) -> None:
    record = copy.deepcopy(LEGACY_AC)
    record["connectionState"] = "Disconnected"
    await setup_entry([record])

    assert hass.states.get(connectivity_id(hass)).state == "off"


async def test_record_without_connection_state_creates_no_sensor(hass: HomeAssistant, setup_entry) -> None:
    record = copy.deepcopy(LEGACY_AC)
    del record["connectionState"]
    await setup_entry([record])

    assert er.async_get(hass).async_get_entity_id("binary_sensor", "frigidaire", "AC-LEGACY-1_connectivity") is None


async def test_failed_poll_makes_connectivity_unavailable(hass: HomeAssistant, setup_entry, poll) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])
    stub.error = frigidaire.FrigidaireException("Request failed", status_code=503)

    await poll()

    assert hass.states.get(connectivity_id(hass)).state == "unavailable"


async def test_a_disconnected_appliance_goes_unavailable_except_connectivity(
    hass: HomeAssistant, setup_entry, poll
) -> None:
    """The cloud keeps serving a disconnected appliance's last values; they are stale, so not shown."""
    _entry, stub = await setup_entry([TELICA_AC], options={"AC-TELICA-1": {"display_light": True}})
    registry = er.async_get(hass)
    ids = {
        platform: registry.async_get_entity_id(platform, "frigidaire", unique_id)
        for platform, unique_id in [
            ("climate", "AC-TELICA-1"),
            ("sensor", "AC-TELICA-1_humidity"),
            ("switch", "AC-TELICA-1_display_light"),
            ("number", "AC-TELICA-1_timer_off"),
        ]
    }
    connectivity = registry.async_get_entity_id("binary_sensor", "frigidaire", "AC-TELICA-1_connectivity")

    stub.records["AC-TELICA-1"] = with_reported(TELICA_AC)
    stub.records["AC-TELICA-1"]["connectionState"] = "Disconnected"
    await poll()

    assert hass.states.get(connectivity).state == "off"
    for entity_id in ids.values():
        assert hass.states.get(entity_id).state == "unavailable", entity_id

    stub.records["AC-TELICA-1"] = TELICA_AC
    await poll()

    assert hass.states.get(connectivity).state == "on"
    for entity_id in ids.values():
        assert hass.states.get(entity_id).state != "unavailable", entity_id


@pytest.mark.parametrize("connection_state", [None, "Connected"])
async def test_an_appliance_not_reported_disconnected_stays_available(
    hass: HomeAssistant, setup_entry, connection_state: str | None
) -> None:
    record = copy.deepcopy(LEGACY_AC)
    if connection_state is None:
        del record["connectionState"]
    else:
        record["connectionState"] = connection_state
    await setup_entry([record])

    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-LEGACY-1")
    assert hass.states.get(entity_id).state != "unavailable"
