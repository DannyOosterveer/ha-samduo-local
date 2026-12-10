# SAMDUO Nex for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![Tests](https://github.com/DannyOosterveer/ha-samduo-local/actions/workflows/tests.yml/badge.svg)](https://github.com/DannyOosterveer/ha-samduo-local/actions/workflows/tests.yml)
[![GitHub release](https://img.shields.io/github/release/DannyOosterveer/ha-samduo-local.svg)](https://github.com/DannyOosterveer/ha-samduo-local/releases)
![Maintained](https://img.shields.io/badge/maintained-yes-brightgreen.svg)
[![License](https://img.shields.io/github/license/DannyOosterveer/ha-samduo-local.svg)](LICENSE)

Local, cloud-free control of the **SAMDUO Nex E6000** plug-in home battery, with
eleven built-in charging strategies: from plain *zero on the meter* to trading on
dynamic energy prices. Everything runs inside the integration; no YAML packages,
no helper automations, no Node-RED.

The modes, their names and their settings behave like those in the
[Zendure zenSDK package by Gielz1986](https://github.com/Gielz1986/Zendure-HA-zenSDK),
so anyone who knows that package feels at home. The implementation is this
integration's own Python and shares no code with it.

> **Status: early.** Built against the SAMDUO Open API Protocol V1.0 and tested
> on a Nex E6000 (firmware 0.0.1.10). Other Nex models speak the same protocol per
> the spec but are untested.

## Supported devices

| Device | Status |
|---|---|
| SAMDUO Nex E6000 | ✅ Tested |
| SAMDUO Nex E6000H | ✅ Tested |
| SAMDUO Nex P2800 Pro | Untested, same protocol per spec |
| SAMDUO Nex BP2800 | Untested, same protocol per spec |

## Requirements

- Home Assistant 2026.3 or newer.
- The battery on the same LAN as Home Assistant (TCP port 3335).
- **"HEMS Managed" switched OFF in the SAMDUO app.** With it on, the battery
  regulates itself on its own P1 meter and silently ignores every command. The
  integration detects this and raises a repair issue.
- For the zero-on-the-meter modes: a power sensor at your meter in watts,
  positive = import, negative = export. A [HomeWizard P1](https://www.home-assistant.io/integrations/homewizard/)
  or any fast P1/CT sensor works.
- For the dynamic modes: a price sensor with today's and tomorrow's prices in its
  attributes, such as [Nordpool](https://github.com/custom-components/nordpool),
  [ENTSO-e](https://github.com/JaccoR/hass-entso-e) or EnergyZero.

⚠️ The battery answers **one TCP connection at a time**. If the sensors stop
updating while the SAMDUO app is open, close the app; the integration reconnects
on its own.

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=DannyOosterveer&repository=ha-samduo-local&category=integration)

Or manually: HACS → Integrations → ⋮ → Custom repositories → add
`https://github.com/DannyOosterveer/ha-samduo-local` as category *Integration*, install
**SAMDUO Nex** and restart Home Assistant.

### Manual

Copy `custom_components/samduo` into your `config/custom_components/` folder and
restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=samduo)

Batteries on the LAN are discovered automatically (mDNS) and show up under
**Settings → Devices & services**. Confirm the discovered battery and give it a
name; the name becomes the prefix of all entity ids (`Samduo` → `sensor.samduo_…`).
Manual setup by IP address is available as a fallback.

The setup flow only asks for the battery itself. The helper sensors come next: go to
**Settings → Devices & services → SAMDUO Nex**, click the **gear icon** of the entry
(the options) and pick:

| Option | What it is for |
|---|---|
| Grid power sensor (P1) | Needed for every zero-on-the-meter mode. Only sensors with device class `power` are listed |
| Energy price sensor | Needed for the dynamic modes |
| Battery capacity | Available/needed energy and remaining-time sensors (default 6 kWh) |
| Poll interval | How often the battery is read and the strategy runs (default 5 s) |
| Setpoint refresh / watchdog timeout | See [Safety](#safety) |

Press **Apply recommended settings** once to load sensible defaults (−300 W to
start charging, 100 W to start discharging, margins of 50 W / 5 W, SOC 10–100 %,
minimum spread 25 %, 3 cheap and 3 expensive periods).

## Modes

Pick a mode with the **Mode** select. The **Strategy** sensor tells you what the
engine is doing right now (for example *Discharging to zero on the meter*).

| Mode | What the battery does |
|---|---|
| **Standby** | Nothing. Control is released and the battery sits idle at 0 W (with *HEMS Managed* off it has no program of its own). |
| **Manual** | Holds the **Manual power** value. Positive = discharge, negative = charge. |
| **Zero on the meter** | Self-consumption: discharges when the house imports more than *Start discharging at*, charges when it exports more than *Start charging at*, and balances the meter to the margins. |
| **Dynamic NOM** | Charges from the grid in the cheapest periods (once per cheap block, again only after the SOC dropped 10 % below the maximum), otherwise zero on the meter. Charging requires the *Spread NOM* to be at least *Minimum spread*. |
| **Dynamic NOM (expensive only)** | Charges in cheap periods; discharges to zero on the meter only during expensive periods; absorbs surplus any time. Idle otherwise. |
| **Dynamic trading** | Charges at full power in cheap periods, discharges at full power in expensive periods. Idle in between. |
| **Dynamic trading + NOM** | Same as trading, but zero on the meter in between. |
| **Smart discharge only** | Zero on the meter, discharging only. |
| **Smart charge only** | Zero on the meter, charging surplus only. |
| **Fast charge** | Full charge power until the maximum SOC. |
| **Fast discharge** | Full discharge power until the minimum SOC. |

Every mode respects the **Minimum SOC** and **Maximum SOC**. With **SOC protection**
on, the battery is topped up to the minimum SOC from the grid when it drops below
it (in daylight, or whenever the house is exporting anyway).

### How zero on the meter works

The first step towards a new target takes 75 % of the demand. From then on every
poll corrects the setpoint by the *Control gain* times the error on the meter:
at 1.0 the battery jumps straight to what the meter asks (the classic "balance at
100 %"), at the default 0.5 it closes half the gap per poll. The lower value is
there because a P1 reading always lags the battery a little (DSMR telegrams every
1 or 10 s, plus the polling of the P1 integration); at 1.0 that lag turns into a
sustained oscillation, at 0.5 it damps out within a few polls. Lower it further
if your meter sensor is slow or filtered, raise it towards 1.0 if your meter is
fast and you want a snappier response. In addition, a correction is only made on a
meter reading that arrived *after* the previous setpoint was written; until then
the setpoint is held.

The *Discharge margin* makes the battery deliver a little more than the house
needs (so the meter sits just below zero); the *Charge margin* leaves a little
export on the meter while charging. A new direction starts only after the
*Direction change delay* (default 10 s), and only beyond the start thresholds, so
meter noise does not make the battery flap. Raise the delay and the thresholds if
quickly switching loads make the battery swap between charging and discharging
more often than you like.

### Dynamic prices

With a price sensor configured, the integration picks the *N cheapest* and
*M most expensive* periods of the day (settings for today and tomorrow; tomorrow's
values roll over at midnight). Periods are hourly by default with 3 cheap and 3
expensive periods; switch **15-minute periods** on for quarter-hourly prices, which
sets both counts to 12 (the same three hours).

- **Spread** = (average expensive − export correction − average cheap) / average cheap, in %.
- **Spread NOM** uses only the expensive periods *after* the first cheap one: energy
  bought at night is only worth the prices it displaces later that day.
- **Manual periods** override the automatic selection for a day. Format:
  `G02:00;G03:00;D18:00-21:00` (G/C = cheap, D/E = expensive, single time = one
  period, range = every period in it).

The **Price periods today/tomorrow** sensors carry the full period list, with
cheap/expensive flags, in their attributes; the dashboard charts are drawn from
them.

## Entities

Entity ids below assume the battery is named *Samduo*. All sensors update every
poll (5 s by default). *Diagnostic* entities are hidden from the default device
view; *Config* entities are the strategy settings and survive a restart.

### Battery telemetry (sensors)

| Entity | Unit | Notes |
|---|---|---|
| `sensor.samduo_battery_soc` | % | State of charge, dynamic battery icon |
| `sensor.samduo_battery_power` | W | **Positive = discharging, negative = charging** |
| `sensor.samduo_battery_status` | | `charging` / `discharging` / `idle` (±10 W deadband) |
| `sensor.samduo_backup_power` | W | Off-grid (EPS) output |
| `sensor.samduo_energy_charged` | kWh | Device counter, `total_increasing`, Energy Dashboard ready |
| `sensor.samduo_energy_discharged` | kWh | Device counter, `total_increasing`, Energy Dashboard ready |
| `sensor.samduo_grid_voltage` | V | Diagnostic |
| `sensor.samduo_grid_frequency` | Hz | Diagnostic |
| `sensor.samduo_off_grid_voltage` | V | Diagnostic |
| `sensor.samduo_battery_voltage` | V | Diagnostic |
| `sensor.samduo_battery_soh` | % | State of health, diagnostic |
| `sensor.samduo_inverter_temperature_1` | °C | Diagnostic |
| `sensor.samduo_inverter_temperature_2` | °C | Diagnostic |
| `sensor.samduo_inverter_status` | | `normal`, or `unknown_<n>` for undocumented states, diagnostic |
| `sensor.samduo_error_code` | | Raw `inv_err1`; bit meanings are not documented by SAMDUO, diagnostic |
| `sensor.samduo_control_time_remaining` | s | Watchdog countdown of the active setpoint, diagnostic |

### Strategy (sensors)

| Entity | Unit | Notes |
|---|---|---|
| `sensor.samduo_strategy` | | What the engine is doing now, e.g. *Discharging to zero on the meter*, *Waiting for demand*, *Charging in a cheap period* |
| `sensor.samduo_power_setpoint` | W | The setpoint currently held on the battery; attribute `controlling` |
| `sensor.samduo_grid_power` | W | Mirror of the configured P1 sensor (positive = import) |
| `sensor.samduo_house_consumption` | W | Grid power + battery power: what the house uses |
| `sensor.samduo_available_energy` | kWh | Energy between the current SOC and the minimum SOC |
| `sensor.samduo_energy_to_full` | kWh | Energy between the current SOC and the maximum SOC |
| `sensor.samduo_remaining_discharge_time` | min | At the current discharge power |
| `sensor.samduo_remaining_charge_time` | min | At the current charge power |
| `sensor.samduo_current_price` | €/kWh | Price of the running period |
| `sensor.samduo_spread` | % | Expensive vs cheap periods today, minus the export correction |
| `sensor.samduo_spread_nom` | % | Same, counting only expensive periods after the first cheap one |
| `sensor.samduo_spread_tomorrow` | % | |
| `sensor.samduo_spread_nom_tomorrow` | % | |
| `sensor.samduo_price_periods_today` | | Number of periods; attributes `periods` (start, end, value, cheap, expensive), `cheap`, `expensive`, `min`, `max` |
| `sensor.samduo_price_periods_tomorrow` | | Same for tomorrow |

### Binary sensors

| Entity | Notes |
|---|---|
| `binary_sensor.samduo_cheap_period` | On during a cheap period |
| `binary_sensor.samduo_expensive_period` | On during an expensive period |
| `binary_sensor.samduo_controlling` | On while the integration holds a setpoint on the battery |
| `binary_sensor.samduo_dynamic_charging` | On while a cheap-period charge is running |
| `binary_sensor.samduo_dynamic_discharging` | On while an expensive-period discharge is running |
| `binary_sensor.samduo_grid_power_sensor` | Connectivity: the P1 sensor is available and fresh, diagnostic |
| `binary_sensor.samduo_control_blocked` | Problem: the battery confirms setpoints but ignores them (HEMS Managed is on), diagnostic |

### Controls

| Entity | Type | Range / options | Notes |
|---|---|---|---|
| `select.samduo_mode` | select | the eleven [modes](#modes) | The one entity that decides what the battery does |
| `number.samduo_manual_power` | number | −2600 … 2600 W | Used in *Manual* mode; positive = discharge |
| `switch.samduo_backup_output` | switch | | Off-grid (EPS) output on the device |
| `button.samduo_release_control` | button | | Selects *Standby* and hands the battery back to itself |
| `button.samduo_apply_recommended_settings` | button | | Loads the recommended values into all settings below |

### Settings (config entities, restored after a restart)

| Entity | Range | Recommended | Notes |
|---|---|---|---|
| `number.samduo_max_charge_power` | 100 … 2600 W | 800 | Upper bound for every charge command |
| `number.samduo_max_discharge_power` | 100 … 2600 W | 800 | Upper bound for every discharge command |
| `number.samduo_start_charging_at` | −1000 … −30 W | −300 | Export at which NOM starts charging |
| `number.samduo_start_discharging_at` | 30 … 1000 W | 100 | Import at which NOM starts discharging |
| `number.samduo_charge_margin` | 0 … 250 W | 50 | Export left on the meter while charging |
| `number.samduo_discharge_margin` | −100 … 250 W | 5 | Extra power delivered while discharging |
| `number.samduo_control_gain` | 0.2 … 1.0 | 0.5 | Fraction of the meter error corrected per poll while balancing |
| `number.samduo_direction_change_delay` | 0 … 900 s | 10 | Minimum time between stopping one direction and starting the other |
| `number.samduo_minimum_soc` | 5 … 50 % | 10 | Discharging stops here; SOC protection tops up to here |
| `number.samduo_maximum_soc` | 50 … 100 % | 100 | Charging stops here |
| `number.samduo_minimum_spread` | 0 … 500 % | 25 | Dynamic modes act only when the spread is at least this |
| `number.samduo_export_correction` | 0 … 0.5 €/kWh | 0 | Taken off the expensive average in the spread |
| `number.samduo_cheap_periods_today` | 0 … 96 | 3 (12 with 15-minute periods) | Number of cheapest periods to charge in |
| `number.samduo_expensive_periods_today` | 0 … 96 | 3 (12 with 15-minute periods) | Number of most expensive periods to discharge in |
| `number.samduo_cheap_periods_tomorrow` | 0 … 96 | 3 (12) | Copied to *today* at midnight |
| `number.samduo_expensive_periods_tomorrow` | 0 … 96 | 3 (12) | Copied to *today* at midnight |
| `text.samduo_manual_periods_today` | | empty | `G02:00;D18:00-21:00` overrides the automatic selection |
| `text.samduo_manual_periods_tomorrow` | | empty | Copied to *today* at midnight, then cleared |
| `switch.samduo_soc_protection` | | on | Top up to the minimum SOC from the grid when below it |
| `switch.samduo_15_minute_periods` | | off | Use quarter-hourly instead of hourly price periods; switching it sets the four period counts to 12 (on) or 3 (off) |

### Sign convention

Battery power and setpoints are **positive = discharging, negative = charging**,
the battery's own convention (and what EMHASS expects). Grid power is positive =
import. Values are never flipped; mind the sign when you combine them with other
integrations.

## Dashboard

[`dashboard/samduo_dashboard.yaml`](dashboard/samduo_dashboard.yaml) is a complete
plug-and-play dashboard: battery, control settings, dynamic prices (cheap periods
green, expensive red, hours gone by faded), and a health view. It needs the
[apexcharts-card](https://github.com/RomRider/apexcharts-card) from HACS.

![SAMDUO Nex dashboard](images/dashboard.png)

1. Settings → Dashboards → **Add dashboard** → *New dashboard from scratch*.
2. Open it → ⋮ → **Edit dashboard** → ⋮ → **Raw configuration editor**.
3. Paste the file and save.

The entity ids assume the battery is named *Samduo*. If you chose another name,
replace `samduo_` with your name.

The entity ids are English in every Home Assistant language (the friendly names
do follow your language), so the file works as it is. Only an install made with
version 0.1.3 or earlier in a non-English Home Assistant has entity ids in that
language; those are kept on update. For Dutch use
[`dashboard/samduo_dashboard_nl.yaml`](dashboard/samduo_dashboard_nl.yaml), for
another language render the file yourself:

```bash
python scripts/make_dashboard.py de > samduo_dashboard_de.yaml
```

## Safety

Every setpoint is written with a watchdog (default 90 s) and refreshed every
30 s. If Home Assistant crashes or loses the network, the battery frees itself
within the watchdog window; no stuck setpoints by design. **Release control**
(or selecting *Standby*) writes a short 0 W hold and stops the refresh.

The zero-on-the-meter modes never steer blind: when the grid power sensor is
unavailable, or has not reported for two minutes, the battery is set to 0 W until
the sensor is back.

### When Home Assistant and the battery lose each other

With *HEMS Managed* off the battery does nothing on its own: it holds the last
setpoint until the watchdog expires and then sits idle at 0 W, whatever the
house is doing. The local Open API (V1.0) has no command to start the battery's
own self-consumption program; that program only runs with *HEMS Managed* on, and
then the battery ignores every command from Home Assistant. So there is no
"steer while connected, self-consume when not" setting to offer; it is one or
the other.

What you can tune is how long a hiccup may last before the battery lets go:
the **Control timeout** option (30 … 3600 s). With 90 s a Wi-Fi dropout of a
minute goes unnoticed; with 600 s a ten-minute one does, at the price of the
battery holding a possibly outdated setpoint that long. As soon as the link is
back the integration resumes polling and refreshing, and takes control again
without any action on your side.

The protocol has no device-side validation, so charge and discharge commands are
clamped to the **Max charge power** / **Max discharge power** settings (default
800 W, the grid-compliant figure; the E6000 inverter is rated 2600 W). Keep these
at or below the limit set in the SAMDUO app.

## Acknowledgements

- SAMDUO, for publishing the Open API Protocol.
- [Gielz1986](https://github.com/Gielz1986/Zendure-HA-zenSDK), whose Zendure
  package defined the modes, settings and manual-period syntax this integration
  behaves like. The code here is an independent implementation.

## License

MIT
