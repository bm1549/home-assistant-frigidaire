# Home Assistant Custom Component for Frigidaire

<!-- ha-marketplace:exclude-start -->
[![Latest Release](https://img.shields.io/github/release/bm1549/home-assistant-frigidaire/all.svg?style=for-the-badge)](https://github.com/bm1549/home-assistant-frigidaire/releases)
[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg?style=for-the-badge)](https://github.com/custom-components/hacs)
[![License](https://img.shields.io/github/license/bm1549/home-assistant-frigidaire?style=for-the-badge)](LICENSE)
[![Maintainer](https://img.shields.io/badge/MAINTAINER-%40bm154969-red?style=for-the-badge)](https://github.com/bm1549)
[![Community Forum](https://img.shields.io/badge/COMMUNITY-FORUM-success?style=for-the-badge)](https://community.home-assistant.io)
<!-- ha-marketplace:exclude-end -->

Controls Wi-Fi [Frigidaire](https://www.frigidaire.com/) air conditioners and dehumidifiers through the
Frigidaire (Electrolux) cloud, the same service the Frigidaire app uses.

It has no local mode. For local control, the third-party
[esphome-frigidaire-ac](https://github.com/BatemanJo9/esphome-frigidaire-ac) project replaces the Wi-Fi board of an
FHWW082WCE window AC with an ESP32; it means opening the unit, and this integration's maintainer has not tested it.

## Use cases

- Cool a room before you get home, or turn the AC off when everyone has left.
- Get notified when the dehumidifier's bucket is full.
- Keep a basement's humidity in check and graph it against the weather.
- Know when an appliance drops off Wi-Fi.
- Get reminded to clean or replace the filter.

## Supported devices

Any air conditioner or dehumidifier that works in the Frigidaire app. Confirmed so far:

- **Window ACs**, including the FHWW082WCE
- **Portable ACs**, including Telica models
- **Dehumidifiers**, including Husky and Eagle models

Not supported: other Frigidaire or Electrolux appliances, such as refrigerators, ranges, ovens and laundry.

## Features

### Air conditioner

- Modes: Cool, Auto (Eco, or Smart on models such as Telica), Fan Only, Dry, Off, and optionally [Heat](#heat-mode)
- Fan: Auto, Low, Medium, High, and Quiet on models that have it
- Target temperature (°F or °C), Sleep preset, vertical swing
- `hvac_action` follows what the appliance reports it is doing, so an Eco unit shows `cooling` or `fan` as it cycles
- Attributes: `check_filter`, `reported_fan_speed`, `active_alerts`, and `current_fan_speed` (an older name for
  `reported_fan_speed`)

### Dehumidifier

- Modes: Normal (Dry), Boost (Continuous), Auto, Sleep
- Target humidity 35–85% in 5% steps
- Fan speed with the [`frigidaire.set_fan_mode`](#actions) action
- Attributes: `current_humidity`, `check_filter`, `fan_mode`, `bin_full`

### Entities

Created for each appliance that reports the value:

| Entity | Type | Notes |
|---|---|---|
| Humidity | Sensor | Some ACs too |
| PM2.5 | Sensor | µg/m³. PM10 is left out: it only ever repeats PM2.5 or a placeholder |
| Wi-Fi Signal | Sensor | Diagnostic, disabled by default |
| Connectivity | Binary sensor | Off when the cloud cannot reach the appliance; the appliance's other entities are then unavailable |
| Compressor | Binary sensor | Real compressor state, on models that report it (such as Husky and Eagle) |
| Condensate Pump, HEPA Filter Inserted | Binary sensors | Diagnostic |
| Compressor Runtime, Total Runtime | Sensors | Diagnostic, disabled by default |
| On Timer, Off Timer | Numbers | 30-minute steps, up to 24 hours |

More are available as [options](#configuration-options).

### Actions

| Action | Fields | Description |
|---|---|---|
| `frigidaire.set_fan_mode` | `fan_mode`: `low`, `medium` or `high` | Sets a dehumidifier's fan speed. Targets Frigidaire `humidifier` entities. |

Everything else uses the standard climate, humidifier and number actions. An action fails with an error when the
appliance refuses it in its current mode (such as a target humidity outside Dry or Continuous) or the command does
not reach Frigidaire.

<!-- ha-marketplace:exclude-start -->
## Installing

### Marketplace or HACS (recommended)

[![Open your Home Assistant instance and open this repository.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bm1549&repository=home-assistant-frigidaire&category=integration)

The badge opens this repository in the Marketplace (Home Assistant 2026.11 and later) or HACS. Click **Download**,
restart Home Assistant if asked, then continue with [Setting up](#setting-up).

### Manual

Copy `custom_components/frigidaire/` from this repository to `/config/custom_components/frigidaire/` and restart
Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Setting up

[![Open your Home Assistant instance and start setting up Frigidaire.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=frigidaire)

1. Go to **Settings → Devices & Services → Add Integration** and choose **Frigidaire**.
2. Choose how you sign in to the Frigidaire app:
   - **Email and password**: the same ones as in the app.
   - **API key**: for Google or Apple sign-in, or if you prefer the official API. On the
     [Electrolux developer portal](https://developer.electrolux.one/dashboard), sign in with your Frigidaire account,
     create an API key, and paste the API key, access token and refresh token.
3. Choose the [options](#configuration-options) for each appliance.

Appliances added to the account later show up without a reload.

An entry keeps its sign-in method. To switch, delete the entry and add it again; entity history and options do not
carry over.

**API key tokens work in one place only.** The refresh token works once, and Home Assistant replaces it as it goes,
so a second Home Assistant or a script using the same tokens signs the other out. Create separate tokens for each.

## Configuration options

Set per appliance during setup, or later under **Settings → Devices & Services → Frigidaire → Configure**. All are
off by default. Saving reloads the integration.

| Option | Appliances | Adds |
|---|---|---|
| Ionizer, Display Light, Child Lock | All | A switch for that setting |
| Check Filter | All | A problem sensor, on when the filter needs cleaning or replacing (`filter_state` says which) |
| Bucket Status | Dehumidifiers | A sensor that shows Full when the bucket needs emptying |
| Filter runtime | All | A sensor for how long the filter has run |
| Enable heat mode | ACs | [Heat](#heat-mode) to the modes |
| Enable compressor estimate | ACs | The [compressor estimate](#compressor-estimate) |
| Cooling hysteresis | ACs | Degrees around the target the estimate ignores (0–10, default 0) |
| Compressor off delay | ACs | Seconds below the target before the estimate shows idle (0–3600, default 300) |

Appliances ignore settings they do not have, so turn on only what yours supports.

### Heat mode

The cloud does not say whether an AC can heat, so Heat is offered only when you turn it on for that appliance.
While heating, `hvac_action` shows what the appliance reports (`heating`, `fan` or `idle`), or nothing if it reports
nothing.

### Compressor estimate

Most ACs do not report their compressor. The estimate guesses from the mode, room temperature and target: running
above the target plus the hysteresis, idle once the room has stayed below the target minus the hysteresis for the off
delay. It adds a Compressor Estimate sensor and sets `hvac_action` to idle when the compressor is estimated to be off.
On models that report the compressor, the real state is used for `hvac_action` instead.

## Data updates

- **Email and password**: the integration fetches the account every 30 seconds.
- **API key**: changes arrive as they happen through a live stream, and the account is fetched every 5 minutes, which
  stays well inside the API's free daily quota.
- After a command, the appliance is fetched again, so the change shows within seconds.
- After a failed fetch, the integration waits longer each time, up to 10 minutes, or as long as Frigidaire asks.

## Examples

### Notify when the dehumidifier's bucket is full

Needs the **Bucket Status** option.

```yaml
automation:
  - alias: "Dehumidifier bucket full"
    triggers:
      - trigger: state
        entity_id: binary_sensor.basement_dehumidifier_bucket_status
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "The basement dehumidifier's bucket is full."
```

### Warn when an appliance has been offline for 15 minutes

```yaml
automation:
  - alias: "Frigidaire appliance offline"
    triggers:
      - trigger: state
        entity_id: binary_sensor.bedroom_ac_connectivity
        to: "off"
        for: "00:15:00"
    actions:
      - action: notify.notify
        data:
          message: "The bedroom AC has been offline for 15 minutes."
```

### Pre-cool the bedroom on hot afternoons

```yaml
automation:
  - alias: "Pre-cool the bedroom"
    triggers:
      - trigger: time
        at: "17:00:00"
    conditions:
      - condition: numeric_state
        entity_id: climate.bedroom_ac
        attribute: current_temperature
        above: 78
    actions:
      - action: climate.set_temperature
        target:
          entity_id: climate.bedroom_ac
        data:
          hvac_mode: cool
          temperature: 72
```

### Run the dehumidifier on high when it is very humid

```yaml
automation:
  - alias: "Dehumidifier on high"
    triggers:
      - trigger: numeric_state
        entity_id: humidifier.basement_dehumidifier
        attribute: current_humidity
        above: 65
    actions:
      - action: frigidaire.set_fan_mode
        target:
          entity_id: humidifier.basement_dehumidifier
        data:
          fan_mode: high
```

Entity IDs follow the appliance names in the Frigidaire app.

## Known limitations

- **Cloud only.** When Frigidaire's cloud or your internet is down, the entities are unavailable and commands fail.
- **Heat is not detected**; turn it on per appliance.
- **Most ACs do not report their compressor**; the estimate is a guess from temperatures.
- **Unsupported settings are ignored** by the appliance without an error.
- **Target humidity** works only in Dry and Continuous modes.
- **Dehumidifier fan speed** has no fan entity; use the `frigidaire.set_fan_mode` action.
- **The sign-in method cannot be changed** without deleting the entry.

## Troubleshooting

- **Integration not in the list?** Restart Home Assistant again, and check the files are in
  `/config/custom_components/frigidaire/`.
- **Sign-in fails?** Use the same email and password as the app. With Google or Apple sign-in, use an API key.
- **Asked to re-authenticate?** Enter the new password, or new API key values, in the prompt; the entry keeps its
  options.
- **No appliances found?** Check they are online in the Frigidaire app.
- **Entities unavailable?** If the Connectivity sensor is off, the appliance is offline; check its Wi-Fi in the app.
  A sensor that shows unknown has a value the appliance did not report this time.
- **"Refused the command in its current state"?** The appliance does not accept that setting in its current mode.
- **"Rate limited by Frigidaire"?** The integration retries by itself. With email and password, signing in to the app
  on many devices uses up the account's sessions.

To report a problem, open the device page, choose **Download diagnostics**, and attach the file to an
[issue](https://github.com/bm1549/home-assistant-frigidaire/issues). Account and appliance identifiers are removed
from it.

## Removing an appliance

An appliance that leaves your Frigidaire account keeps its device, with unavailable entities, because the cloud
sometimes leaves out an appliance for one fetch. To delete it, open the device and choose **Delete**. While the
integration is loaded, it refuses for an appliance that is still on the account. If a deleted appliance comes back,
it gets a new device.

## Removing the integration

1. Go to **Settings → Devices & Services → Frigidaire** and delete each entry.
2. Uninstall Frigidaire from the Marketplace or HACS, or delete `/config/custom_components/frigidaire/`, then
   restart Home Assistant.
3. For an API key entry, you can also delete the key on the
   [Electrolux developer portal](https://developer.electrolux.one/dashboard).

## Quality

A self-assessment against the Bronze, Silver, Gold and Platinum rules of the Home Assistant
[integration quality scale](https://contributors.home-assistant.io/core/quality-scale/), which awards custom
integrations no official tier. [`quality_scale.yaml`](custom_components/frigidaire/quality_scale.yaml) gives each
rule's status and the reason for each exemption. `tests/test_quality_scale.py` checks what a test can, and CI
requires over 95% test coverage of every module.

## Development

```bash
python scripts/install_test_requirements.py   # at the versions Home Assistant pins
pytest --cov=custom_components/frigidaire --cov-report=term-missing --cov-report=json
python scripts/check_coverage.py   # fails if any module is at 95% or below
```

`scripts/check_deprecations.py` finds deprecated Home Assistant APIs before users see the warnings: it checks every
`homeassistant` import and re-runs the tests while recording deprecation warnings.

```bash
python scripts/check_deprecations.py              # exits 1 if it finds anything
python scripts/check_deprecations.py --skip-tests  # import check only
```

The `Home Assistant deprecations` workflow runs it daily against the newest release and keeps one issue up to date
with what it finds.
