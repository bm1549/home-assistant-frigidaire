# Home Assistant Custom Component for Frigidaire

[![Latest Release](https://img.shields.io/github/release/bm1549/home-assistant-frigidaire/all.svg?style=for-the-badge)](https://github.com/bm1549/home-assistant-frigidaire/releases)
[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg?style=for-the-badge)](https://github.com/custom-components/hacs)
[![License](https://img.shields.io/github/license/bm1549/home-assistant-frigidaire?style=for-the-badge)](LICENSE)
[![Maintainer](https://img.shields.io/badge/MAINTAINER-%40bm154969-red?style=for-the-badge)](https://github.com/bm1549)
[![Community Forum](https://img.shields.io/badge/COMMUNITY-FORUM-success?style=for-the-badge)](https://community.home-assistant.io)

A Home Assistant integration for Frigidaire WiFi-connected appliances, using the Frigidaire 2.0 (Electrolux) cloud API.

This integration needs Frigidaire's cloud and has no local-network mode. For local-only control, the community project [esphome-frigidaire-ac](https://github.com/BatemanJo9/esphome-frigidaire-ac) replaces the appliance's Wi-Fi board with an ESP32 running ESPHome; it is documented for an FHWW082WCE window AC. It requires opening the unit and wiring in a level shifter, and it is third-party and has not been tested by this integration's maintainer.

## Supported Devices

- **Air Conditioners** — window, portable, and inverter models
- **Dehumidifiers**

## Features

### Air Conditioner

- HVAC modes: Cool, Auto (Eco, or Smart on models that list Smart and not Eco, such as Telica portable ACs), Fan Only, Dry, Off
- Fan speed: Auto, Low, Medium, High, plus Quiet on models that list it (such as Telica portable ACs) or have been set to it from the Frigidaire app
- Target temperature control (°F and °C)
- Preset modes: Sleep
- Swing modes: Vertical, Off
- ON/OFF timer control (30-minute increments, up to 24 hours)
- Extra state attributes: `check_filter`, `reported_fan_speed`, and `active_alerts`;
	the legacy `current_fan_speed` alias is retained for existing templates
- `hvac_action` reflects the mode the appliance reports it is *actually* running, so an
	Eco/Auto unit shows `cooling` vs `fan` as it cycles rather than the requested mode

### Optional Heat Mode

For an air conditioner you have confirmed can heat, enable **Enable heat mode (confirmed heat-capable device only)**
during setup or under **Settings → Devices & Services → Frigidaire → Configure**. This per-appliance option is off by
default; neither a model name nor this checkbox detects heating capability. Disabling it removes Heat from that device's
available modes. Other devices and the existing temperature limits (60–90 °F / 16–32 °C) are unchanged.

Heat selection and activity are separate: `hvac_mode` stays `heat` while cloud-reported activity can show `heating`, `fan`,
or `idle`. Missing or unrecognized activity without compressor telemetry is unknown, not a cooling-based temperature
estimate. These are cloud reports, not independent confirmation that the appliance is producing heat. Without the opt-in,
unsupported heat reports do not fall back to `cooling`.

### Dehumidifier

- Modes: Normal (Dry), Boost (Continuous), Auto, Sleep
- Target humidity control (35-85%, 5% steps)
- Fan speed control via the `frigidaire.set_fan_mode` service: `low`, `medium`, `high`
- Extra state attributes: `current_humidity`, `check_filter`, `fan_mode`, `bin_full`

### Automatic Entities

These are created automatically, but only for appliances that actually report the
underlying value — no extra API polling is involved, since all of it arrives in the same
cloud response the climate and dehumidifier entities already use.

| Entity | Type | Description |
|---|---|---|
| Humidity | Humidity sensor | Room relative humidity, on appliances with a humidity sensor (including some ACs) |
| PM2.5 | PM2.5 sensor | Particulate concentration in µg/m³, on appliances with an air-quality sensor |
| Wi-Fi Signal | Signal strength sensor | RSSI in dBm plus a `link_quality` attribute. Diagnostic and **disabled by default** — enable it from the device page when troubleshooting |
| Connectivity | Connectivity binary sensor | Whether the cloud can currently reach the appliance. Worth alerting on: a disconnected appliance keeps serving its last-known values, so every other entity looks healthy while its data silently goes stale |
| Compressor | Running binary sensor | Real compressor state, on models that report it (Husky and Eagle dehumidifiers do). Also drives `hvac_action` on an AC and `action` on a dehumidifier that reports it |
| Condensate Pump | Running binary sensor | Diagnostic, on models that report it |
| HEPA Filter Inserted | Binary sensor | Diagnostic, on models that report it |
| Compressor Runtime, Total Runtime | Duration sensors | Lifetime counters on models that report them. Diagnostic and **disabled by default** |
| On Timer, Off Timer | Number | Always on air conditioners; on dehumidifiers that report timers |

`pm10` is deliberately **not** exposed. On the appliances observed so far it alternates
between a fixed placeholder value and a value identical to `pm25`, so it carries no
information `pm25` does not already provide.

### Optional Entities

During setup — or at any time via **Configure** — you can enable additional entities per device:

| Entity | Type | Description |
|---|---|---|
| Ionizer (Clean Air Mode) | Switch | Toggles the ionizer/clean air feature |
| Display Light | Switch | Toggles the unit's display panel light |
| Child Lock | Switch | Locks the physical controls on the unit |
| Check Filter | Problem binary sensor | On for `CLEAN`, `CHANGE`, or `BUY`; exposes `filter_state` for notification automations |
| Bucket Status | Binary sensor | Full/Empty for the water bucket; dehumidifiers only, unavailable on models that report no bucket signal |
| Filter Runtime | Duration sensor | Cumulative filter runtime reported by the appliance in native seconds; Home Assistant handles display-unit conversion |
| Compressor Estimate | Running binary sensor | Opt-in temperature-based estimate for air conditioners; also refines `hvac_action` while enabled |

Each device is configured independently, so a home with both an AC and a dehumidifier can have different entities enabled for each.
Filter runtime and the raw diagnostic attributes reuse the appliance platform's normal cloud response and do not add API polling.

### Optional Compressor Estimate

The Frigidaire API does not expose physical compressor telemetry. For air conditioners, **Enable compressor estimate**
adds a diagnostic binary sensor that estimates compressor activity from operating mode, ambient temperature, and target
temperature. It does not use `fanSpeedState`, which can retain its last value while the appliance is off.

The option is disabled by default. While disabled, `hvac_action` retains the integration's standard behavior. While enabled,
the same coordinator-owned estimate changes `hvac_action` from cooling or drying to idle after the configured temperature
deadband and off delay are satisfied. On appliances that report `modeState`, that real telemetry is used for `hvac_action`
instead and enabling the option only adds the Compressor Estimate sensor. Above the upper deadband boundary the estimate
is running, below the lower boundary the off-delay timer runs, and between the boundaries the previous estimate is
retained. It reuses the normal coordinator response and does not add cloud polling.

If a standalone threshold signal is sufficient and changing `hvac_action` is not needed, Home Assistant's Threshold helper
and a template binary sensor with `delay_off` can implement that externally instead. Helpers create separate entities; they
cannot override the Frigidaire climate entity's own `hvac_action` property.

## Installing

### HACS (Recommended)

1. Open HACS in Home Assistant.
2. Go to **Integrations** and search for **Frigidaire**.
3. Click **Download** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration** and search for **Frigidaire**.
5. Choose a sign-in method (see [Signing in](#signing-in)) and enter its details.

### Manual

1. Clone or download this repo.
2. Copy the `custom_components/frigidaire/` folder into `/config/custom_components/frigidaire/` on your HA instance.
3. Restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration** and search for **Frigidaire**.
5. Choose a sign-in method (see [Signing in](#signing-in)) and enter its details.

Appliances added to your Frigidaire account appear on the next poll without a reload.

## Signing in

Setup starts by asking how you sign in. Each entry uses one method for its whole life.

### Email and password

For accounts that sign in to the Frigidaire app with an email address and password. Enter the
same email and password as in the app. The integration polls the cloud every 30 seconds.

Existing entries use this method and keep working unchanged after upgrading.

### API key (beta)

For accounts that sign in to the Frigidaire app with **Google or Apple**, which have no password
to enter, or for anyone who prefers the official Electrolux API. This method is labelled **beta**
while it gains real-world use.

1. Sign in to the [Electrolux developer portal](https://developer.electrolux.one/dashboard) with your
   Frigidaire account.
2. Create an API key. The portal shows three values: the **API key**, an **access token** and a
   **refresh token**.
3. In Home Assistant, choose **API key (beta), required for Google or Apple sign-in** and paste the
   three values.

Changes reach Home Assistant through a live event stream as they happen, and the integration
fetches everything again every 5 minutes (and after the stream reconnects, at most once per 5
minutes) to stay in step. This keeps well inside the free plan's daily request quota; if the quota
is used up anyway, the integration waits as long as the API asks before trying again. If the
network is down when the access token needs refreshing, the integration keeps retrying and recovers
by itself once it is back; it asks to re-authenticate only when the API rejects the tokens.

**Refresh tokens work only once.** Home Assistant swaps the token pair for a new one as it goes and
saves the new pair at once. If two Home Assistant instances, or Home Assistant and a script, share
one token pair, the first to refresh it signs the other out. Generate a separate API key and token
pair for each. For the same reason the setup form refuses the tokens an entry already uses.

### Changing the sign-in method

There is no switch between methods. To change, delete the Frigidaire entry under
**Settings → Devices & Services** and add the integration again with the other method. The same
account cannot be set up twice, so the old entry must go first. Entity history and per-appliance
options (the extra controls chosen during setup) do not carry over, so note them before deleting.

## Reporting a problem

Open the device page, choose **Download diagnostics** from its menu, and attach the file to the issue. It contains the raw cloud record for that appliance with account and appliance identifiers removed, which is what every model-specific fix has needed.

## Reconfiguring Optional Entities

Go to **Settings → Devices & Services → Frigidaire → Configure** to change which optional entities are enabled for each device.

## Upgrading from <=0.1.26

The 0.1.27 release introduces device grouping, per-device switch configuration, and sleep mode as a preset on AC entities. After upgrading:

1. Copy the new files and restart Home Assistant — your existing climate and dehumidifier entities will continue to work without any reconfiguration.
2. To enable the new switch entities, go to **Settings → Devices & Services → Frigidaire → Configure** and select the switches you want for each device.

## If something goes wrong

- **Integration doesn't show up in the list?** Restart HA one more time. Also double-check the folder path — it should be `/config/custom_components/frigidaire/`, not nested deeper.
- **Login keeps failing?** Make sure you're using the same email and password as the Frigidaire mobile app. No extra spaces. If you sign in to the app with Google or Apple, use the [API key](#api-key-beta) method instead.
- **Changed your Frigidaire password, or the API key stopped working?** Home Assistant shows a **Re-authenticate** prompt on the integration; enter the new password, or a new API key, access token and refresh token from the developer portal, and the entry reloads. No need to remove and re-add it. The prompt keeps the entry's method; see [Changing the sign-in method](#changing-the-sign-in-method) to switch.
- **No devices after a successful login?** Open the Frigidaire app and confirm your appliances are online there. If the app can't see them, HA won't either.

Found a bug or have an idea? Open an [issue](https://github.com/bm1549/home-assistant-frigidaire/issues). PRs are welcome too.

## Development

Run the tests against the Home Assistant version pinned in `requirements_test.txt`:

```bash
pip install -r requirements_test.txt
pytest
```

Home Assistant announces removals a year or more ahead, but only tells the *user* — a warning in
their log, once the integration touches the deprecated thing. To find those before someone files an
issue about them, `scripts/check_deprecations.py` checks every `homeassistant` import and enum
member against the installed core, and re-runs the suite while recording the deprecation warnings
core logs:

```bash
python scripts/check_deprecations.py            # exits 1 if it finds anything
python scripts/check_deprecations.py --skip-tests  # import scan only, no test run
```

The `Home Assistant deprecations` workflow runs it daily against the newest Home Assistant release
and keeps a single issue up to date with what it finds, closing it once nothing is left.
