"""Climate entity behaviour for air conditioners."""

import frigidaire
import pytest
from frigidaire.testing import LEGACY_AC, TELICA_AC, TELICA_CAPABILITIES, with_capabilities, with_reported
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

OFF_AC = with_reported(LEGACY_AC, applianceState="OFF", mode="OFF")


def climate_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-LEGACY-1")
    assert entity_id is not None
    return entity_id


async def set_hvac_mode(hass: HomeAssistant, entity_id: str, hvac_mode: str, settle) -> None:
    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": hvac_mode}, blocking=True
    )
    await settle()


async def test_running_cool_unit_reports_cool_and_cooling(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([LEGACY_AC])

    state = hass.states.get(climate_id(hass))
    assert state.state == "cool"
    assert state.attributes["hvac_action"] == "cooling"
    assert state.attributes["current_temperature"] == 75
    assert state.attributes["temperature"] == 72
    assert state.attributes["fan_mode"] == "auto"
    assert state.attributes["swing_mode"] == "off"
    assert state.attributes["preset_mode"] == "none"


async def test_powered_off_unit_reports_off(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([OFF_AC])

    state = hass.states.get(climate_id(hass))
    assert state.state == "off"
    assert state.attributes["hvac_action"] == "off"


async def test_set_hvac_mode_on_running_unit_always_sends_power_then_mode(
    hass: HomeAssistant, setup_entry, settle
) -> None:
    """The cloud reports desired state, so RUNNING may be stale; power-on must not be skipped."""
    _entry, stub = await setup_entry([LEGACY_AC])

    await set_hvac_mode(hass, climate_id(hass), "fan_only", settle)

    assert stub.commands == [("executeCommand", frigidaire.Power.ON), ("mode", frigidaire.Mode.FAN)]


async def test_set_hvac_mode_from_off_sends_power_mode_then_setpoint(hass: HomeAssistant, setup_entry, settle) -> None:
    """The setpoint goes last: engaging the mode restores the appliance default and wipes an earlier value."""
    _entry, stub = await setup_entry([OFF_AC])

    await set_hvac_mode(hass, climate_id(hass), "cool", settle)

    assert stub.commands == [
        ("executeCommand", frigidaire.Power.ON),
        ("mode", frigidaire.Mode.COOL),
        ("temperatureRepresentation", frigidaire.Unit.FAHRENHEIT),
        ("targetTemperatureF", 72),
    ]


async def test_turn_off_sends_mode_off(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])

    await set_hvac_mode(hass, climate_id(hass), "off", settle)

    assert stub.commands == [("mode", frigidaire.Mode.OFF)]


# The session cap is the password method's.
@pytest.mark.parametrize("auth_method", ["password"])
async def test_failed_poll_marks_climate_unavailable_and_logs(
    hass: HomeAssistant, setup_entry, caplog: pytest.LogCaptureFixture, poll
) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])
    stub.error = frigidaire.SessionCapError("Request failed", status_code=429, error_code="cas_3403")

    await poll()

    assert hass.states.get(climate_id(hass)).state == "unavailable"
    assert "Rate limited by Frigidaire (status=429, error=cas_3403)" in caplog.text


async def test_hvac_action_prefers_reported_mode_state(hass: HomeAssistant, setup_entry) -> None:
    """In eco the requested mode says nothing about what the unit is doing; modeState does."""
    await setup_entry([with_reported(TELICA_AC, mode="eco", modeState="cool")])

    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-TELICA-1")
    state = hass.states.get(entity_id)
    assert state.state == "auto"
    assert state.attributes["hvac_action"] == "cooling"


async def test_hvac_action_fan_from_mode_state(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(TELICA_AC, mode="eco", modeState="fanOnly")])

    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-TELICA-1")
    assert hass.states.get(entity_id).attributes["hvac_action"] == "fan"


async def test_hvac_action_falls_back_to_mode_when_mode_state_absent(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(LEGACY_AC, mode="FANONLY")])

    assert hass.states.get(climate_id(hass)).attributes["hvac_action"] == "fan"


async def test_mode_state_overrides_a_concrete_requested_mode(hass: HomeAssistant, setup_entry) -> None:
    """modeState wins even when the requested mode is itself an activity, not just in eco."""
    await setup_entry([with_reported(TELICA_AC, mode="cool", modeState="fanOnly")])

    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-TELICA-1")
    assert hass.states.get(entity_id).attributes["hvac_action"] == "fan"


async def test_hvac_action_falls_back_to_drying_for_dry_mode(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(LEGACY_AC, mode="DRY")])

    assert hass.states.get(climate_id(hass)).attributes["hvac_action"] == "drying"


async def test_reported_fan_speed_attributes(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([LEGACY_AC])  # fanSpeedState LOW

    attributes = hass.states.get(climate_id(hass)).attributes
    assert attributes["reported_fan_speed"] == "low"
    assert attributes["current_fan_speed"] == "low"


async def test_unknown_reported_fan_speed_is_still_exposed(hass: HomeAssistant, setup_entry) -> None:
    """A speed this integration does not know is passed through lowercased, as it always was."""
    await setup_entry([with_reported(LEGACY_AC, fanSpeedState="TURBO")])

    assert hass.states.get(climate_id(hass)).attributes["reported_fan_speed"] == "turbo"


async def test_reported_compressor_state_beats_everything_else(hass: HomeAssistant, setup_entry) -> None:
    """Real telemetry, where a model reports it, decides hvac_action."""
    await setup_entry([with_reported(LEGACY_AC, mode="COOL", compressorState="off")])
    assert hass.states.get(climate_id(hass)).attributes["hvac_action"] == "idle"


async def test_compressor_on_in_dry_mode_is_drying(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(LEGACY_AC, mode="DRY", compressorState="on")])
    assert hass.states.get(climate_id(hass)).attributes["hvac_action"] == "drying"


async def test_compressor_off_with_fan_running_is_fan(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(TELICA_AC, mode="eco", modeState="fanOnly", compressorState="off")])
    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-TELICA-1")
    assert hass.states.get(entity_id).attributes["hvac_action"] == "fan"


# Quiet fan speed (#179): offered only where the unit lists it or has reported it.

FAN_MODES = ["auto", "low", "medium", "high"]
FAN_MODES_WITH_QUIET = ["auto", "quiet", "low", "medium", "high"]


def telica_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", "AC-TELICA-1")
    assert entity_id is not None
    return entity_id


async def test_quiet_is_offered_when_the_capabilities_list_it(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([with_capabilities(TELICA_AC, TELICA_CAPABILITIES)])
    entity_id = telica_id(hass)

    assert hass.states.get(entity_id).attributes["fan_modes"] == FAN_MODES_WITH_QUIET

    await hass.services.async_call(
        "climate", "set_fan_mode", {"entity_id": entity_id, "fan_mode": "quiet"}, blocking=True
    )
    await settle()

    assert stub.commands == [("fanSpeedSetting", frigidaire.FanSpeed.QUIET)]
    assert hass.states.get(entity_id).attributes["fan_mode"] == "quiet"


@pytest.mark.parametrize(
    "record",
    [LEGACY_AC, TELICA_AC, with_capabilities(TELICA_AC, {"fanSpeedSetting": {"values": {"AUTO": {}, "LOW": {}}}})],
    ids=["legacy", "unknown-capabilities", "not-listed"],
)
async def test_quiet_is_not_offered_otherwise(hass: HomeAssistant, setup_entry, record: dict) -> None:
    await setup_entry([record])
    entity_id = er.async_get(hass).async_get_entity_id("climate", "frigidaire", record["applianceId"])

    assert hass.states.get(entity_id).attributes["fan_modes"] == FAN_MODES


async def test_quiet_set_elsewhere_is_shown_and_then_kept(hass: HomeAssistant, setup_entry, poll) -> None:
    """A unit set to quiet from the app supports it, even when its capabilities are unknown."""
    _entry, stub = await setup_entry([TELICA_AC])
    entity_id = telica_id(hass)

    stub.records["AC-TELICA-1"] = with_reported(TELICA_AC, fanSpeedSetting="quiet")
    await poll()
    state = hass.states.get(entity_id)
    assert state.attributes["fan_mode"] == "quiet"
    assert state.attributes["fan_modes"] == FAN_MODES_WITH_QUIET

    stub.records["AC-TELICA-1"] = with_reported(TELICA_AC, fanSpeedSetting="low")
    await poll()
    assert hass.states.get(entity_id).attributes["fan_modes"] == FAN_MODES_WITH_QUIET


async def test_quiet_is_refused_where_it_is_not_offered(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "climate", "set_fan_mode", {"entity_id": climate_id(hass), "fan_mode": "quiet"}, blocking=True
        )
    await settle()

    assert stub.commands == []


# Telica SMART: the library sends HVAC auto as SMART where the capabilities list SMART and not ECO.


async def test_auto_is_sent_as_eco_to_an_ac_without_smart(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])

    await set_hvac_mode(hass, climate_id(hass), "auto", settle)

    assert stub.commands == [("executeCommand", frigidaire.Power.ON), ("mode", frigidaire.Mode.ECO)]


async def test_auto_is_sent_as_smart_to_an_ac_that_lists_smart_and_not_eco(
    hass: HomeAssistant, setup_entry, settle
) -> None:
    _entry, stub = await setup_entry([with_capabilities(TELICA_AC, TELICA_CAPABILITIES)])
    entity_id = telica_id(hass)

    await set_hvac_mode(hass, entity_id, "auto", settle)

    assert stub.commands == [("executeCommand", frigidaire.Power.ON), ("mode", frigidaire.Mode.SMART)]
    assert hass.states.get(entity_id).state == "auto"


async def test_a_unit_in_smart_reports_auto(hass: HomeAssistant, setup_entry, caplog: pytest.LogCaptureFixture) -> None:
    await setup_entry([with_reported(TELICA_AC, mode="smart", modeState="cool")])

    state = hass.states.get(telica_id(hass))
    assert state.state == "auto"
    assert state.attributes["hvac_action"] == "cooling"
    assert "Unsupported HVAC mode" not in caplog.text
