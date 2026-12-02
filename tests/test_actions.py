"""Entity actions and the integration's own action: what they send, and how they fail.

Every action reports a failure as a translated Home Assistant error: ``ServiceValidationError``
when the input or the appliance's state is wrong, ``HomeAssistantError`` when the command does not
get through. A raw library error never reaches the caller.
"""

import frigidaire
import pytest
import voluptuous as vol
from frigidaire.testing import DEHUMIDIFIER, LEGACY_AC, TELICA_AC, with_reported
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

DOMAIN = "frigidaire"


def entity_id(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    found = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert found is not None
    return found


# --- failures ---


async def test_a_command_that_does_not_get_through_raises_a_translated_error(
    hass: HomeAssistant, setup_entry, settle
) -> None:
    _entry, stub = await setup_entry([LEGACY_AC], options={"AC-LEGACY-1": {"display_light": True}})
    stub.command_error = frigidaire.FrigidaireException("timed out")

    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": entity_id(hass, "switch", "AC-LEGACY-1_display_light")}, blocking=True
        )

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "command_failed"
    assert str(raised.value) == "The command did not reach Bedroom AC: timed out"
    assert stub.commands == []


async def test_rejected_credentials_on_a_command_raise_and_start_reauth(
    hass: HomeAssistant, setup_entry, settle
) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])
    stub.command_error = frigidaire.AuthenticationError("expired")

    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            "climate",
            "set_fan_mode",
            {"entity_id": entity_id(hass, "climate", "AC-LEGACY-1"), "fan_mode": "low"},
            blocking=True,
        )
    await settle()

    assert raised.value.translation_key == "command_auth_failed"
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_an_unknown_dehumidifier_mode_is_refused(hass: HomeAssistant, setup_entry) -> None:
    _entry, stub = await setup_entry([DEHUMIDIFIER])

    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call(
            "humidifier",
            "set_mode",
            {"entity_id": entity_id(hass, "humidifier", "DH-1"), "mode": "turbo"},
            blocking=True,
        )

    assert raised.value.translation_key == "invalid_mode"
    assert str(raised.value).startswith("turbo is not a dehumidifier mode. Use one of: ")
    assert stub.commands == []


# --- the set_fan_mode action ---


async def test_set_fan_mode_action_exists_without_a_loaded_entry(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, DOMAIN, {})

    assert hass.services.has_service(DOMAIN, "set_fan_mode")


async def test_set_fan_mode_action_sends_the_fan_speed(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([DEHUMIDIFIER])

    await hass.services.async_call(
        DOMAIN,
        "set_fan_mode",
        {"entity_id": entity_id(hass, "humidifier", "DH-1"), "fan_mode": "high"},
        blocking=True,
    )
    await settle()

    assert stub.commands == [("fanSpeedSetting", frigidaire.FanSpeed.HIGH)]


async def test_set_fan_mode_action_refuses_an_unknown_speed(hass: HomeAssistant, setup_entry) -> None:
    _entry, stub = await setup_entry([DEHUMIDIFIER])

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "set_fan_mode",
            {"entity_id": entity_id(hass, "humidifier", "DH-1"), "fan_mode": "turbo"},
            blocking=True,
        )

    assert stub.commands == []


# --- what the entity actions send ---


async def test_dehumidifier_power_and_mode(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([DEHUMIDIFIER])
    target = {"entity_id": entity_id(hass, "humidifier", "DH-1")}

    await hass.services.async_call("humidifier", "turn_off", target, blocking=True)
    await hass.services.async_call("humidifier", "turn_on", target, blocking=True)
    await hass.services.async_call("humidifier", "set_mode", {**target, "mode": "boost"}, blocking=True)
    await settle()

    assert stub.commands[:2] == [
        ("executeCommand", frigidaire.Power.OFF),
        ("executeCommand", frigidaire.Power.ON),
    ]
    assert ("mode", frigidaire.Mode.CONTINUOUS) in stub.commands[2:]


async def test_dehumidifier_reports_unknown_modes_as_none(hass: HomeAssistant, setup_entry, caplog) -> None:
    await setup_entry([with_reported(DEHUMIDIFIER, mode="SOMETHING_NEW", alerts=["BUCKET_FULL"])])

    state = hass.states.get(entity_id(hass, "humidifier", "DH-1"))

    assert state.attributes.get("mode") is None
    assert "Unsupported dehumidifier mode 'SOMETHING_NEW'" in caplog.text


async def test_climate_setters(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([TELICA_AC])
    target = {"entity_id": entity_id(hass, "climate", "AC-TELICA-1")}

    await hass.services.async_call("climate", "set_temperature", {**target, "temperature": 70}, blocking=True)
    await hass.services.async_call("climate", "set_fan_mode", {**target, "fan_mode": "high"}, blocking=True)
    await hass.services.async_call("climate", "set_preset_mode", {**target, "preset_mode": "sleep"}, blocking=True)
    await settle()

    assert ("fanSpeedSetting", frigidaire.FanSpeed.HIGH) in stub.commands
    assert any(key == "sleepMode" for key, _value in stub.commands)
    state = hass.states.get(target["entity_id"])
    assert state.attributes["temperature"] == 70
    assert state.attributes["fan_mode"] == "high"
    assert state.attributes["preset_mode"] == "sleep"


async def test_climate_swing_on_a_unit_with_a_louver(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([with_reported(LEGACY_AC, verticalSwing="OFF")])
    target = {"entity_id": entity_id(hass, "climate", "AC-LEGACY-1")}

    await hass.services.async_call("climate", "set_swing_mode", {**target, "swing_mode": "vertical"}, blocking=True)
    await settle()

    assert any(key == "verticalSwing" for key, _value in stub.commands)
    assert hass.states.get(target["entity_id"]).attributes["swing_mode"] == "vertical"


async def test_climate_reports_fan_speed_state_and_alerts(hass: HomeAssistant, setup_entry) -> None:
    await setup_entry([with_reported(TELICA_AC, fanSpeedState="turbo", alerts=["FILTER"])])

    attributes = hass.states.get(entity_id(hass, "climate", "AC-TELICA-1")).attributes

    assert attributes["reported_fan_speed"] == attributes["current_fan_speed"]
    assert "active_alerts" in attributes


async def test_timer_set_and_read_back(hass: HomeAssistant, setup_entry, settle) -> None:
    _entry, stub = await setup_entry([LEGACY_AC])
    off_timer = entity_id(hass, "number", "AC-LEGACY-1_timer_off")
    on_timer = entity_id(hass, "number", "AC-LEGACY-1_timer_on")

    await hass.services.async_call("number", "set_value", {"entity_id": off_timer, "value": 3700}, blocking=True)
    await hass.services.async_call("number", "set_value", {"entity_id": on_timer, "value": 1800}, blocking=True)
    await settle()

    # Snapped to the appliance's 30-minute steps.
    assert any(value == 3600 for _key, value in stub.commands)
    assert any(value == 1800 for _key, value in stub.commands)
    assert float(hass.states.get(off_timer).state) == 3600


async def test_a_refused_command_is_a_validation_error(hass: HomeAssistant, setup_entry) -> None:
    _entry, stub = await setup_entry([DEHUMIDIFIER])
    stub.command_error = frigidaire.CommandRejectedError("not now")

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "humidifier",
            "set_humidity",
            {"entity_id": entity_id(hass, "humidifier", "DH-1"), "humidity": 50},
            blocking=True,
        )
