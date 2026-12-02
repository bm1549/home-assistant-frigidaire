"""Keep quality_scale.yaml honest.

Core checks these with hassfest and its own pylint plugin, neither of which runs on a custom
integration's claims. These tests cover what can be checked from the files: the file's format,
and the rules a later change could quietly break (names, icons, field descriptions, exception
messages, PARALLEL_UPDATES). Rules that need a person, like the documentation ones, are checked
in review.
"""

import importlib
import json
import re
from pathlib import Path

import frigidaire
import pytest
import yaml
from frigidaire.testing import DEHUMIDIFIER, LEGACY_AC, TELICA_AC
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.frigidaire.auth import METHODS
from custom_components.frigidaire.binary_sensor import BINARY_SENSOR_DESCRIPTIONS
from custom_components.frigidaire.config_flow import _device_schema
from custom_components.frigidaire.const import PLATFORMS
from custom_components.frigidaire.coordinator import ERROR_MESSAGES
from custom_components.frigidaire.sensor import SENSOR_DESCRIPTIONS
from custom_components.frigidaire.switch import SWITCH_DESCRIPTIONS

INTEGRATION = Path(__file__).resolve().parent.parent / "custom_components" / "frigidaire"
STRINGS = json.loads((INTEGRATION / "translations" / "en.json").read_text())
ICONS = json.loads((INTEGRATION / "icons.json").read_text())
QUALITY_SCALE = yaml.safe_load((INTEGRATION / "quality_scale.yaml").read_text())["rules"]

# https://contributors.home-assistant.io/core/quality-scale/rules/
RULES = {
    "bronze": [
        "action-setup",
        "appropriate-polling",
        "brands",
        "common-modules",
        "config-flow",
        "config-flow-test-coverage",
        "dependency-transparency",
        "docs-actions",
        "docs-conditions",
        "docs-high-level-description",
        "docs-installation-instructions",
        "docs-removal-instructions",
        "docs-triggers",
        "entity-event-setup",
        "entity-unique-id",
        "has-entity-name",
        "runtime-data",
        "test-before-configure",
        "test-before-setup",
        "unique-config-entry",
    ],
    "silver": [
        "action-exceptions",
        "config-entry-unloading",
        "docs-configuration-parameters",
        "docs-installation-parameters",
        "entity-unavailable",
        "integration-owner",
        "log-when-unavailable",
        "parallel-updates",
        "reauthentication-flow",
        "test-coverage",
    ],
    "gold": [
        "devices",
        "diagnostics",
        "discovery",
        "discovery-update-info",
        "docs-data-update",
        "docs-examples",
        "docs-known-limitations",
        "docs-supported-devices",
        "docs-supported-functions",
        "docs-troubleshooting",
        "docs-use-cases",
        "dynamic-devices",
        "entity-category",
        "entity-device-class",
        "entity-disabled-by-default",
        "entity-translations",
        "exception-translations",
        "icon-translations",
        "reconfiguration-flow",
        "repair-issues",
        "stale-devices",
    ],
    "platinum": ["async-dependency", "inject-websession", "strict-typing"],
}
CLAIMED_TIERS = ("bronze", "silver", "gold")


def status(rule: str) -> str:
    value = QUALITY_SCALE[rule]
    return value if isinstance(value, str) else value["status"]


# --- the file ---


def test_the_file_lists_every_rule_and_nothing_else() -> None:
    assert set(QUALITY_SCALE) == {rule for rules in RULES.values() for rule in rules}


def test_every_status_is_valid_and_every_exemption_says_why() -> None:
    for rule, value in QUALITY_SCALE.items():
        assert status(rule) in ("done", "todo", "exempt"), rule
        if status(rule) == "exempt":
            assert isinstance(value, dict) and value.get("comment", "").strip(), f"{rule} is exempt without a reason"


@pytest.mark.parametrize("tier", CLAIMED_TIERS)
def test_every_rule_up_to_gold_is_done_or_exempt(tier: str) -> None:
    open_rules = [rule for rule in RULES[tier] if status(rule) == "todo"]
    assert open_rules == []


# --- rules a change could break ---


@pytest.mark.parametrize("platform", PLATFORMS)
def test_every_platform_sets_parallel_updates(platform: str) -> None:
    module = importlib.import_module(f"custom_components.frigidaire.{platform}")
    assert isinstance(getattr(module, "PARALLEL_UPDATES", None), int)


def schema_keys(schema) -> set[str]:
    return {str(key) for key in schema.schema}


def flow_fields() -> list[tuple[str, dict, set[str]]]:
    """Each form step's strings, with the fields its real schema has."""
    config = STRINGS["config"]["step"]
    ac = type("Appliance", (), {"destination": frigidaire.Destination.AIR_CONDITIONER})()
    device = schema_keys(_device_schema({}, ac))
    steps = [
        ("config.device", config["device"], device),
        ("options.device", STRINGS["options"]["step"]["device"], device),
        ("config.reauth_confirm", config["reauth_confirm"], set()),
    ]
    for name, method in METHODS.items():
        steps.append((f"config.{name}", config[name], schema_keys(method.SCHEMA)))
        steps[2][2].update(schema_keys(method.REAUTH_SCHEMA))
    return steps


@pytest.mark.parametrize(("name", "step", "fields"), flow_fields(), ids=[name for name, *_ in flow_fields()])
def test_every_flow_field_has_a_label_and_a_description(name: str, step: dict, fields: set[str]) -> None:
    assert set(step["data"]) == fields
    assert set(step["data_description"]) == fields


def test_every_entity_description_has_a_translated_name() -> None:
    keys = {
        "binary_sensor": {description.key for description in BINARY_SENSOR_DESCRIPTIONS},
        "sensor": {description.key for description in SENSOR_DESCRIPTIONS},
        "switch": {description.key for description in SWITCH_DESCRIPTIONS},
        "number": {"timer_on", "timer_off"},
    }
    for domain, domain_keys in keys.items():
        assert domain_keys == set(STRINGS["entity"][domain]), domain
        for key in domain_keys:
            assert STRINGS["entity"][domain][key]["name"], f"{domain}.{key}"


async def test_every_entity_has_a_translated_name_or_is_the_main_entity(hass: HomeAssistant, setup_entry) -> None:
    every_option = {
        key: True
        for key in (
            "clean_air_mode",
            "display_light",
            "ui_lock",
            "check_filter",
            "bucket_status",
            "filter_runtime",
            "compressor",
        )
    }
    entry, _stub = await setup_entry(
        [LEGACY_AC, TELICA_AC, DEHUMIDIFIER],
        options={"AC-LEGACY-1": every_option, "AC-TELICA-1": every_option, "DH-1": every_option},
    )

    entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert entries
    for entity in entries:
        assert entity.has_entity_name, entity.entity_id
        if entity.translation_key is None:
            # The appliance's own climate or humidifier entity, named after the device.
            assert entity.domain in ("climate", "humidifier"), entity.entity_id
            assert entity.original_name is None
        else:
            assert STRINGS["entity"][entity.domain][entity.translation_key]["name"], entity.entity_id


def test_every_icon_belongs_to_a_translated_entity_or_action() -> None:
    for domain, keys in ICONS["entity"].items():
        for key in keys:
            assert key in STRINGS["entity"][domain], f"{domain}.{key}"
    assert set(ICONS["services"]) == set(STRINGS["services"])


def test_no_entity_sets_its_icon_in_code() -> None:
    for module in INTEGRATION.rglob("*.py"):
        assert not re.search(r"_attr_icon\b|\bicon\s*=|def icon\(", module.read_text()), module.name


def test_every_action_and_field_is_translated() -> None:
    services = yaml.safe_load((INTEGRATION / "services.yaml").read_text())
    assert set(services) == set(STRINGS["services"])
    for name, service in services.items():
        assert set(service.get("fields", {})) == set(STRINGS["services"][name]["fields"])
        for field in service.get("fields", {}).values():
            if key := field.get("selector", {}).get("select", {}).get("translation_key"):
                options = set(field["selector"]["select"]["options"])
                assert set(STRINGS["selector"][key]["options"]) == options


def test_every_raised_exception_has_a_message() -> None:
    used = set(ERROR_MESSAGES)
    for module in INTEGRATION.rglob("*.py"):
        used |= set(re.findall(r'translation_key="([a-z_]+)"', module.read_text()))
        used |= set(re.findall(r'rejected(?:: str)?\s*=\s*"([a-z_]+)"', module.read_text()))
    # Entity names pass their key as a variable, so every literal key here is an exception's.
    assert used <= set(STRINGS["exceptions"])
    assert {"command_rejected", "humidity_rejected", "invalid_mode"} <= used


def test_log_messages_match_the_translated_ones() -> None:
    for key, message in ERROR_MESSAGES.items():
        assert STRINGS["exceptions"][key]["message"] == message
