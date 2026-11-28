## 🏷️ EP Cube Integration v1.8.3 — Time of Use sensor fixes, and a price-triggered export example

> **TL;DR** — the Time of Use schedule sensor no longer drops to `none` for the last minute of every night, and it now says which days are work days. Plus a ready-made package that exports when the export price is high, without Predbat. Thanks to @deanobanks93 for testing on a real TOU cube.

### 🐛 Fixed

- **No gap at midnight.** The EP Cube app ends a day's last period at 23:59 rather than 24:00, so `sensor.ep_cube_tou_schedule` went to `none` from 23:59 to midnight every night. A period ending at 23:59 now runs to midnight. The `periods` attribute still shows 23:59 as the end, matching the app.

### ✨ New

- **Which days are which.** You choose your work days in the app, so they are not always Monday to Friday. The sensor now has:
  - `work_days`: the days the work-day schedule covers, as numbers (1 = Monday … 7 = Sunday), for example `[1, 2, 3, 4, 5]`
  - `non_work_days`: the same for the other schedule, for example `[6, 7]`
  - `today`: `work_days` or `non_work_days`, whichever applies today
- **Example: price-triggered export.** [`examples/ha_config/packages/ep_cube_price_export.yaml`](../examples/ha_config/packages/ep_cube_price_export.yaml) exports in any half hour whose export price is at or above your threshold, while the battery is above a minimum level, and stops at your reserve. The price comes from the Octopus Energy integration's export rate, found by itself; with another supplier, change two marked lines. Each export ends with its half hour and the cube returns to the mode it was in. Needs Dynamic tariff set up in the EP Cube app, and Predbat not in control. See README step 8.

### ⚠️ Worth knowing

- Period prices stay `null`: the cloud sends the Time of Use periods without a price, and the costs entered elsewhere in the app are not read yet.
- The price export returning a cube to Time of Use mode afterwards has not yet been tried on a real TOU cube. Feedback welcome.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
