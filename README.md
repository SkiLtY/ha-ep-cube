<div align="center">

# ☀️ EP Cube Integration ☀️

**Home Assistant integration for the Canadian Solar EP Cube residential battery**
*monitor it, force a charge or export, and let Predbat optimise it against your tariff*

[![HA Version](https://img.shields.io/badge/Home%20Assistant-2026.3%2B-41BDF5?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Build](https://img.shields.io/github/actions/workflow/status/SkiLtY/ha-ep-cube/validate.yml?label=CI)](../../actions)
[![Release](https://img.shields.io/github/v/release/SkiLtY/ha-ep-cube?label=Release&color=41BDF5)](https://github.com/SkiLtY/ha-ep-cube/releases)
[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5?logo=home-assistant&logoColor=white)](https://hacs.xyz)

</div>

---

<div align="center">

![EP Cube dashboard — the Now tab: live headline, day plan, animated power flow and forecast chart](docs/dashboard.gif)

*A live drop-in Lovelace dashboard that mirrors the EP Cube mobile app — animated power flow, mode-aware controls, ships with the integration.*

</div>

---

## ✨ What You Get

- 🔋 **Sensors for every cube state** — battery, power flow, energy by day / month / year / lifetime, per-string solar, Time of Use schedule, battery cycles and warranty, plus EV charger power and energy when the cube reports a charger
- 🎛️ **Controls** — operating mode, reserves and Dynamic tariff prices from Home Assistant
- ⏱️ **Force a charge or an export**, no Predbat needed — a service call with a duration, and the cube goes back to its previous mode afterwards
- ⚡ **Predbat shim** — translates Predbat's plan into the cube's modes and schedule, for automatic optimisation against tariffs such as **Octopus Agile**
- 🎨 **Drop-in animated dashboard** mirroring the EP Cube mobile app — power flow, mode picker, mode-specific control cards
- 🌍 **Multi-region** — EU live, US/JP/Other supported via config-flow region picker
- 🔐 **One-time email + password setup** with silent re-auth on token expiry — no JSESSIONID-paste UX, no recurring auth chores
- 🩺 **Download diagnostics** for bug reports, with your login and serial numbers removed
- 🧪 **Automated test suite + CI** on every PR

---

## ⚡ Quick Start

**1. Install via HACS**

HACS → search for *Canadian Solar EP Cube* → Download → restart Home Assistant when prompted.

**2. Add the integration**

Settings → *Devices & services* → *Add integration* → search **Canadian Solar EP Cube** → enter your **region**, the **email + password** for the EP Cube mobile app, and submit.

The integration runs the captcha-solving login flow, fetches your device list, and registers all its entities under one device. Optional behaviour is set afterwards: see [Configure options](#-configure-options).

<details>
<summary>Manual install (without HACS, or for pre-release testing)</summary>

```bash
cd /path/to/homeassistant/config
mkdir -p custom_components
git clone https://github.com/SkiLtY/ha-ep-cube /tmp/ha-ep-cube
cp -r /tmp/ha-ep-cube/custom_components/ep_cube custom_components/
```

Restart HA, then continue from step 2 above.

</details>

> [!TIP]
> **Want Predbat / Octopus Agile optimisation too?** After the integration is live, also:
> 1. Copy `examples/ha_config/` into your HA config dir (or merge into your existing `configuration.yaml`) — adds the daily-kWh sensors and rate helpers Predbat needs.
> 2. Install Predbat via the [`nipar44/predbat_addon` Docker container](https://github.com/nipar44/predbat_addon). Full runbook in [docs/PREDBAT.md](docs/PREDBAT.md).
>
> **Want the animated power-flow dashboard?** See [Dashboard](#-dashboard) — a few HACS frontend cards + one paste of `dashboards/ep_cube.yaml`.

---

## 🌍 Supported Regions

| Region | Host | Status |
|--------|------|--------|
| **EU** | `monitoring-eu.epcube.com` | ✅ Verified live (UK, DE, IT, NL, FR, ES, …) |
| **US** | `epcube-monitoring.com` (path prefix `/app-api`) | 🧪 Experimental — host derived from public sources, not live-tested. Please open an issue with your result. |
| **JP** | `monitoring-jp.epcube.com` | ⬜ Untested |
| **Other** | User-supplied | Escape hatch for AU, CA, custom mocks, or any market where the above is wrong. Capture the host from your app's network traffic and paste it in. |

---

## 📡 Sensors

All grouped under one device per EP Cube. Names are the entity IDs without the `sensor.ep_cube_` prefix, as a new English-language install creates them; older installs keep the IDs they started with.

| Group | Sensors |
|-------|---------|
| **Battery** | `battery_soc` · `battery_energy` (kWh stored) · `battery_capacity` · `battery_power` · `battery_charged_today` · `battery_discharged_today` |
| **Battery life** | `battery_discharged_lifetime` · `battery_cycles_estimated` · `warranty_end_date` |
| **Power flow** | `grid_power` · `solar_power` · `load_power` |
| **Solar strings** | `pv1_power` · `pv1_voltage` · `pv1_current`, and the same for `pv2` to `pv4` (3 and 4 are off by default) |
| **EV charger** | `ev_charger_power` · `ev_charger_today` (only when the cube reports a charger) |
| **Right now** | `self_consumption_right_now` · `self_sufficiency_right_now` · `grid_flow_right_now` |
| **Today (kWh)** | `solar_today` · `solar_dc_today` · `solar_ac_today` · `backup_loads_today` · `grid_import_today` · `grid_export_today` · `grid_net_today` |
| **Yesterday (kWh)** | `solar_yesterday` · `backup_loads_yesterday` · `grid_import_yesterday` · `grid_export_yesterday` · `grid_net_yesterday` |
| **This month (kWh)** | `solar_this_month` · `backup_loads_this_month` · `grid_import_this_month` · `grid_export_this_month` |
| **This year (kWh)** | `solar_this_year` · `backup_loads_this_year` · `grid_import_this_year` · `grid_export_this_year` |
| **Lifetime (kWh)** | `solar_lifetime` · `backup_loads_lifetime` · `grid_import_lifetime` · `grid_export_lifetime` (for the Energy dashboard; they keep the cloud's lifetime figure across restarts; a glitch is ignored but a genuine new count is followed) |
| **Efficiency (%)** | `self_sufficiency` · `self_sufficiency_today` · `self_sufficiency_yesterday` · `self_consumption_today` · `self_consumption_yesterday` |
| **Mode + reserve** | `operating_mode` · `reserve_soc` · `reserve_your_setting` · `charge_limit_soc` · `winter_mode` · `winter_protect_soc` |
| **Time of Use** | `tou_schedule` — the band running now, with the next change and every slot as attributes |
| **Dynamic tariff** | `dynamic_buy_below_price` · `dynamic_sell_above_price` (only while the cube is in Dynamic mode) · `import_price_cube_tariff` · `export_price_cube_tariff` (off by default) |
| **Eco (the app's estimates)** | `coal_saved_today` · `coal_saved_this_year` · `trees_planted_today` · `trees_planted_this_year` |
| **Earnings + outages** | `earnings_yesterday` · `grid_outages_lifetime` · `off_grid_runtime_lifetime` |
| **Diagnostics** | `system_status` · `signal_level` · `connection_type` · `firmware_version` · `comms_module_version` · `model` · `serial_number`, plus a few more hidden or off by default |

There are also four binary sensors (`binary_sensor.ep_cube_…`): `online`, `fault`, `alert` and `firmware_auto_update`. What the status codes mean is in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

> [!TIP]
> **Monthly + yearly rollups are cube-native** — they read the cube's own boundary-aware accounting via `queryDataElectricityV2 scope=2/3`. Don't drift if HA is down at month/year roll, unlike HA-side `utility_meter` helpers (which previous releases shipped as a workaround).

> [!NOTE]
> **`backup_loads_today` / `backup_loads_yesterday` are install-dependent.** They count kWh delivered through the cube's backup-output terminal — *not* "loads that stayed up during an outage". If your installer wired the whole house through the backup terminal (common in the UK with a critical-loads panel), these sensors read as whole-house consumption. If only essential circuits are wired through the backup output, you'll see just fridge / lighting / router etc. Outage-resilience under UK G99/G100 regs requires a separate **EPS Gateway**; without one the cube refuses to supply via the backup terminal during an actual grid outage even though it meters kWh through it under normal grid-up operation.

---

## 🔧 Configure options

Settings → *Devices & services* → *Canadian Solar EP Cube* → *Configure*:

| Option | What it does |
|--------|--------------|
| **Force export mode** | How Predbat's export windows run. *TOU peak* (default) drains the battery to the house but never to the grid; *Dynamic tariff* really exports, stopping at Predbat's target |
| **Force charge mode** | How Predbat's charge windows and `ep_cube.force_charge` run. *Time of use* (default) charges until the window ends; *Dynamic tariff* stops at the target; *Backup mode* also charges to the target (at least 50%), and is a workaround for cubes whose Dynamic charge is capped at about 1 kW |
| **PV string names** | Optional names for the solar strings, such as *East roof*. Entity IDs and history don't change |
| **Change the Dynamic tariff** | Pick the country, region, supplier and tariffs the cube uses in Dynamic mode, the same setting as in the EP Cube app |

The *Dynamic tariff* modes need Dynamic tariff already set up in the EP Cube app.

---

## ⚙️ Services

### Predbat Shim (`services.py`)

All shim services accept only an optional `device_id`. Window and SoC parameters are read from the entities Predbat publishes — see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full contract.

| Service | Purpose |
|---------|---------|
| `ep_cube.charge_start` | Force grid charge until end of Predbat's planned charge window; target SoC from `best_charge_limit` |
| `ep_cube.charge_stop` | Cancel active charge override, restore baseline |
| `ep_cube.discharge_start` | Force discharge until end of planned export window; target SoC from `best_export_limit` |
| `ep_cube.discharge_stop` | Cancel active discharge override |
| `ep_cube.charge_freeze` | Hold battery at current SoC until end of charge window |
| `ep_cube.discharge_freeze` | Alias for `charge_freeze`; end-time taken from export window |
| `ep_cube.idle` | Restore baseline TOU schedule |

### Force export and force charge (no Predbat needed)

| Service | Purpose |
|---------|---------|
| `ep_cube.force_charge` | Charge from the grid for `duration_minutes` (1-240), stopping at `target_pct`. Done the way your *Force charge mode* option says: with Dynamic tariff it stops at the target; with the time-of-use off-peak option there is no target, so it charges until the time is up; with the Backup option it charges to the target (a target below 50% is raised to 50%) |
| `ep_cube.force_charge_stop` | End a forced charge early and return to the previous mode |
| `ep_cube.force_export` | Export battery energy to the grid for `duration_minutes` (1-240), stopping at `reserve_pct` (never below the cube's own self-consumption reserve) |
| `ep_cube.force_export_stop` | End a forced export early and return to the previous mode |

All four take an optional `device_id`. Forced export uses the cube's Dynamic tariff mode, so Dynamic tariff must already be set up in the EP Cube app (so does forced charge, if you chose that mode). The cube returns to its previous mode at the end of the window, with the same revert and watchdog Predbat's exports use. While Predbat is controlling the cube (its `switch.predbat_set_read_only` is off) `force_export` and `force_charge` are refused, because Predbat would replace it with its own plan. With Predbat in read-only (monitor) mode, or without Predbat, it works; the stop services always work. Example:

```yaml
action: ep_cube.force_export
data:
  duration_minutes: 120
  reserve_pct: 40
```

> [!IMPORTANT]
> **v1.0 is an opinionated Predbat bridge.** The integration treats Predbat as the single source of truth for time-of-use control. There is no user-facing TOU writer service. If the cube has user-painted TOU slots while Predbat is installed, an HA Repair issue offers a one-click wipe to hand control back to Predbat. Manual TOU painting belongs in the EP Cube mobile app or a different integration ([Bobsilvio/epcube](https://github.com/Bobsilvio/epcube) is a good fit for fixed-tariff non-Predbat users).

Mode switching and reserve-SoC writes are exposed as **entities**, not services:

```
select.ep_cube_operating_mode
switch.ep_cube_allow_charging_from_grid
switch.ep_cube_daylight_saving_time
number.ep_cube_self_consumption_reserve
number.ep_cube_backup_reserve
number.ep_cube_set_dynamic_buy_below_price
number.ep_cube_set_dynamic_sell_above_price
```

Call `select.select_option` / `switch.turn_on` / `number.set_value` from automations. Some are available only in the mode they apply to: the two switches, for example, need Time of Use mode.

The two **Dynamic price** numbers (p/kWh, 0 to 500) set the Dynamic tariff's buy-below and sell-above prices from Home Assistant, for people who set them by hand instead of through Predbat. They are available only while the cube is in Dynamic tariff mode, and not while a forced export or charge is running (the integration owns the prices then). Like the force services, a change is refused while Predbat is controlling the cube (its read-only switch off); the value stays readable. Two combinations are refused because they are exactly what a forced export writes and could be mistaken for one left over after a restart: a buy-below of 0 with a sell-above from 0 to 5. Use a buy-below of 0.01 or a sell-above above 5 instead. The reserve level for Dynamic mode is the existing `number.ep_cube_self_consumption_reserve`. You can also force a grid import or export by hand with them while the cube is in Dynamic mode: set sell-above to 0 (with buy-below above 0, for example 0.01) to export, or set both to 500 to import at any price and never sell. Unlike `force_export` and `force_charge` there is no timer, revert or watchdog, so remember to set them back; the charge stops at the cube's own Charging Limit SoC, which these numbers do not change.

---

## 🧩 Helper Config (Optional)

The integration installs cleanly on a default HA setup. Two optional extras live in [`examples/ha_config/`](examples/ha_config/):

- **`packages/ep_cube.yaml`** — Riemann daily kWh sensors (load / PV / signed grid import / signed grid export), monthly + yearly battery charge and discharge totals, and `input_number` charge / discharge rate entities.
- **`configuration.yaml`** — minimal example showing the `homeassistant.packages` block.

| Use case | Need the package? |
|----------|:-----------------:|
| Running Predbat | ✅ Yes — `load_today` is a hard dependency; `charge_rate`/`discharge_rate` must be writable `input_number` entities |
| Energy dashboard, or monthly / yearly solar and grid totals | ❌ No — built in |
| Monthly / yearly battery charge and discharge totals | ✅ Yes |
| Just install and view live sensors | ❌ No |

**To install:** copy `examples/ha_config/` into your HA config directory (merging into any existing `configuration.yaml`), then restart HA.

---

## 📊 Dashboard

[`dashboards/ep_cube.yaml`](dashboards/ep_cube.yaml) is a drop-in Lovelace dashboard mirroring the EP Cube mobile app, with these views:

| View | What it shows |
|------|---------------|
| **Now** | A "right now" headline (what the cube is doing, battery full by, next charge / export, live price), a plan strip for the day, the animated power flow, and a ±2 h power chart with Predbat's forecast dotted |
| **Today** | Power / Battery / Prices charts (tabs) plus energy-cost and energy cards |
| **Yesterday** | The same charts and cards for the previous day |
| **Week** | The last 7 days, plus week-to-date energy and cost cards (needs the weekly package below) |
| **Month** | Month-to-date energy and cost, with a chart and table of Octopus's billed bought / sold / net cost for each day, for this month and last month (needs the same package; the net is shown with and without the standing charge) |
| **Control** | Operating-mode picker and mode-specific control cards that swap automatically when you change mode |

**Install steps:**

1. **Install these HACS frontend cards**, then reload your browser:
   - **Power Flow Card Plus** by [flixlix](https://github.com/flixlix/power-flow-card-plus)
   - **ApexCharts Card** by [RomRider](https://github.com/RomRider/apexcharts-card)
   - **Tabbed Card**
   - **Lovelace Card-mod** by [thomasloven](https://github.com/thomasloven/lovelace-card-mod)
   - **HTML Jinja2 Template card**
2. **New dashboard** — Settings → Dashboards → Add Dashboard → "New dashboard from scratch" (title: *EP Cube*, icon: `mdi:home-battery`).
3. **Paste YAML** — open dashboard → Edit → ⋮ → *Raw configuration editor* → replace contents with [`dashboards/ep_cube.yaml`](dashboards/ep_cube.yaml) → Save.
4. **Week-to-date cards (optional)** — copy [`examples/ha_config/packages/ep_cube_weekly.yaml`](examples/ha_config/packages/ep_cube_weekly.yaml) into your `/config/packages/` folder next to `ep_cube.yaml` and restart HA. The cards read zero until the weekly meters have data. The two billed-cost automations in that file mention your Octopus meter serial and MPAN, so replace the `<...>` parts with the ones in your own entity names first. If you copied an earlier version of this file, replace it with the new one: the old billed meters could only add increases, so they under-counted the week. The new file also adds the month totals the Month tab reads.
5. **EV bubble on the Energy Flow card (optional, only if your cube reports an EV charger)** — copy [`examples/ha_config/packages/ep_cube_ev.yaml`](examples/ha_config/packages/ep_cube_ev.yaml) next to the others, restart HA, then uncomment the marked lines in the Energy Flow card of `ep_cube.yaml`. Home then shows the house on its own, with the car as its own bubble.
6. **Hands-off helpers (optional, for Predbat users)** — copy [`examples/ha_config/packages/ep_cube_watchdog.yaml`](examples/ha_config/packages/ep_cube_watchdog.yaml) into `/config/packages/` and replace the two `<...>` parts (your notify action and your Predbat add-on's slug). It restarts Predbat a few minutes after Home Assistant starts, and sends you a notification if the cube stops reporting, Predbat stops planning, or the Solcast forecast goes stale.
7. **Fixed-hours export (optional, without Predbat)** — copy [`examples/ha_config/packages/ep_cube_fixed_export.yaml`](examples/ha_config/packages/ep_cube_fixed_export.yaml) into `/config/packages/` and restart. It creates five helpers (on/off, start time, end time, minimum battery level, reserve level) and an automation that calls `ep_cube.force_export` at the start time, for example 17:00 to 19:00 while the battery is above 40%. The cube returns to its normal mode by itself at the end. It needs Dynamic tariff set up in the EP Cube app, and it will not run while Predbat is controlling the cube (put Predbat in read-only mode, or leave it out).
8. **Price-triggered export (optional, without Predbat)** — copy [`examples/ha_config/packages/ep_cube_price_export.yaml`](examples/ha_config/packages/ep_cube_price_export.yaml) into `/config/packages/` and restart. It exports in any half hour whose export price is at or above your threshold (for example 25p/kWh) while the battery is above a minimum level, and stops at your reserve level. The price comes from the Octopus Energy integration's export rate, found by itself; with another supplier, change the two marked lines to point at your own price sensor. Each export ends by itself when its half hour does, and the cube goes back to the mode it was in (Self-Consumption, Time of Use or Backup). The same needs apply as for the fixed-hours export: Dynamic tariff set up in the EP Cube app, and Predbat not in control.

> [!NOTE]
> The charts and cost tiles also assume the **Octopus Energy** integration (rate and billed-cost sensors) and **Predbat** (plan entities such as `predbat.soc_kw_best`). Entity IDs for your own Octopus meters are written into the YAML — search for `octopus_energy_electricity_` and replace them with yours. Without Predbat the forecast lines and plan strip stay empty.

> [!TIP]
> Entity IDs assume the default device name `EP Cube`. If you renamed the device, or have multiple cubes, edit the YAML accordingly — HA appends `_2`, `_3`, etc. to disambiguate.

---

## ⚡ Energy Dashboard

The integration ships cube-native daily kWh sensors that wire straight into HA's **Energy dashboard** (Settings → Dashboards → Energy) — no helper package needed.

| Slot | Entity |
|------|--------|
| Solar production | `sensor.ep_cube_solar_today` |
| Grid consumption | `sensor.ep_cube_grid_import_today` |
| Return to grid | `sensor.ep_cube_grid_export_today` |
| Home battery: energy charged | `sensor.ep_cube_battery_charged_today` |
| Home battery: energy discharged | `sensor.ep_cube_battery_discharged_today` |

> [!TIP]
> Prefer Riemann-integrated power-to-energy sensors instead? The optional [helper package](#-helper-config-optional) ships `sensor.ep_cube_import_today` / `sensor.ep_cube_export_today` derived from `sensor.ep_cube_grid_power`. Useful if you don't trust the cube's daily-counter midnight roll, or want sub-minute resolution.

---

<details>
<summary><h2>🛠️ For contributors</h2></summary>

Pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) for how, and for the licence contributions come under (MIT).

### 💡 Why This Exists

The EP Cube has **no documented local API** — no Modbus, no MQTT. All control goes through Canadian Solar's cloud via mobile-app endpoints.

One existing community integration exists ([Bobsilvio/epcube](https://github.com/Bobsilvio/epcube)) but carries no licence file, so it cannot legally be forked. This is a **clean-room build**.

**The original goal:** working Octopus Agile tariff optimisation via [Predbat](https://github.com/springfall2008/batpred). Predbat operates on a rate-based, time-windowed contract; the EP Cube exposes a mode + TOU-schedule contract. This integration includes a **shim service layer** that translates between the two.

### 🗺 Architecture

```mermaid
graph TB
    subgraph Cloud ["☁️ Canadian Solar Cloud"]
        EP[monitoring-eu.epcube.com]
    end

    subgraph HA ["🏠 Home Assistant"]
        INT[ep_cube integration]
        SHIM[Predbat shim<br/>services.py]
        STATE[predbat_state.py]
        SENS[sensors + control entities]
    end

    subgraph Predbat ["📈 Predbat container"]
        PB[nipar44/predbat_addon]
        OCT[Octopus Agile rates]
        SOL[Solcast PV forecast]
    end

    EP <-->|Bearer token auth<br/>silent re-auth| INT
    INT --> SENS
    PB -->|best_charge_* / best_export_* entities| STATE
    STATE --> SHIM
    SHIM -->|switchMode writes| INT
    OCT --> PB
    SOL --> PB
```

### 📁 Layout

```
ha-ep-cube/
├── custom_components/ep_cube/      ← HA integration
│   ├── services.py                 ← Predbat shim service handlers
│   └── predbat_state.py            ← Reads predbat.best_charge_* / best_export_* entities
├── mock_server/                    ← FastAPI mock of the EP Cube cloud (dev without hardware)
├── dashboards/
│   └── ep_cube.yaml                ← Lovelace dashboard (animated power flow + mode controls)
├── examples/
│   └── ha_config/                  ← Drop-in YAML for Predbat helpers + Energy dashboard rollups
├── docs/
│   ├── ARCHITECTURE.md             ← Predbat shim contract + design notes
│   ├── PREDBAT.md                  ← Predbat install + tariff (BottlecapDave) + Solcast runbook
│   ├── PHASE_3_2.md                ← Bearer-token + captcha refactor notes
│   ├── MITMPROXY_SETUP.md          ← Cloud-API capture tooling (for contributors)
│   ├── TROUBLESHOOTING.md          ← Known wire-level gotchas
│   └── predbat_apps.yaml.example   ← Predbat custom-inverter template
└── docker-compose.yml              ← HA + mock-server stack
```

### 🚀 Dev Setup

**Requires Docker.**

```bash
git clone https://github.com/SkiLtY/ha-ep-cube
cd ha-ep-cube
docker compose up -d
```

This brings up:

| Service | URL | Notes |
|---------|-----|-------|
| Home Assistant | http://localhost:8123 | `custom_components/ep_cube/` volume-mounted |
| Mock EP Cube cloud | http://localhost:8765 | FastAPI mock of the mobile-app surface |

Add the integration via HA's UI:

1. Settings → Devices & services → Add integration → *Canadian Solar EP Cube*
2. Region: **Other** (escape hatch for custom hosts)
3. Base URL: `http://mock:8765` (Docker network DNS)
4. API prefix: `/api`
5. Username + password: any string — the mock accepts anything and returns a stub Bearer token

The mock's `deviceList` resolves a single device (`devId=5613`); no manual ID needed.

### Running Tests

```bash
pip install -r requirements-test.txt
pytest
```

Tests use [`pytest-homeassistant-custom-component`](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component) and run without Docker. The CI matrix (`.github/workflows/validate.yml`) runs the same on **Python 3.12** against every PR and weekly. (3.13 is pending an aiodns/pycares fix in HA's test stack.)

Coverage spans: API client (envelope unwrapping, 403→re-auth retry, `switch_mode` verification), Predbat shim (idempotency, baseline snapshotting, auto-revert), `predbat_state` parsing, config flow (region routing + migration), and entity registration.

### 🏗 HA Install Type

This stack uses **HA Container** (lightweight, no Supervisor). HA Container cannot install add-ons — Predbat runs as a sibling **`nipar44/predbat_addon`** Docker container (the upstream-recommended replacement for the now-deprecated AppDaemon install path). See [docs/PREDBAT.md](docs/PREDBAT.md).

</details>

---

## 🛣 Releases

What changed in each version is on the [releases page](https://github.com/SkiLtY/ha-ep-cube/releases). Bug reports and ideas are welcome in the [issues](https://github.com/SkiLtY/ha-ep-cube/issues).

---

## ☕ About + Support

> **Hacking life to keep it simple. Solving technical challenges along the way.**
>
> I'm an integration engineer who loves taking complex technical puzzles and turning them into simple solutions.
>
> When I'm not at a terminal, you'll usually find me logging miles in the pool or on the bike, training for that next aquabike event.
>
> If any of my tools, scripts, or tinkering have helped you solve a challenge of your own, tossing a ko-fi in the tank helps keep the engine running. Thanks for the support! ☕

<div align="center">

[![ko-fi](https://img.shields.io/badge/Ko--fi-Buy_me_a_coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white)](https://ko-fi.com/SkiLtY)

</div>

— **Michael Skilton** ([@SkiLtY](https://github.com/SkiLtY))

---

## 🙏 Acknowledgements

Finding my way around the EP Cube cloud started from the API notes in [lowsbarrel/epcube-ha](https://github.com/lowsbarrel/epcube-ha) (MIT). Several routes listed there, including the tariff and earnings ones, don't exist on the EU server; what I found while testing them, including the Dynamic-tariff (`dynamicPrice`) routes, went back upstream in [lowsbarrel/epcube-ha#14](https://github.com/lowsbarrel/epcube-ha/pull/14), which has been merged.

The EV charger sensors (and the EV share of the house load), the Home Assistant–local-midnight reset of the battery charged/discharged counters and the fix for the cloud's midnight zero reading in the battery energy come from [Eric Fisher (@eafisher11)](https://github.com/eafisher11/ha-ep-cube), who built and tested them on a US cube. Thank you.

---

## 📄 Licence

MIT — see [LICENSE](LICENSE).

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
