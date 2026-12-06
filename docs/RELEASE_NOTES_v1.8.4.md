## 🏷️ EP Cube Integration v1.8.4 — Download diagnostics

> **TL;DR** — a new **Download diagnostics** button on the device page gives you the cube's raw Time of Use settings, with your login and serial numbers removed. It is for bug reports: newer firmware can add schedule slot types the integration doesn't know about, and this shows exactly what the cube sent. Thanks to @stromberg-kingdom for the report that led to it.

### ✨ New

- **Download diagnostics.** Settings → Devices & services → EP Cube → the three-dot menu on the device → *Download diagnostics*. The file holds:
  - the cube's `getSwitchMode` answer, exactly as received
  - `keys_not_written_back`: any setting in that answer which the integration would **not** send back when it restores the cube's schedule (for example a slot type added by new firmware)
  - the schedule as the integration reads it, the saved baseline from an override in progress, and your options
- **Private by design.** Your username, password, token, cube ID and serial numbers are replaced with `**REDACTED**`, as is any field whose name looks like an e-mail address, a password, a token or a serial number. It makes one read-only request to the cloud, the same one the integration already polls.

### ⚠️ Worth knowing

- **This release does not yet fix** [#27](https://github.com/SkiLtY/ha-ep-cube/issues/27): on firmware V1.3.8 a *forced discharge* slot set in the app is removed when the integration switches the cube back to Time of Use. The diagnostics file is what's needed to fix it safely. Until then, re-add the slot in the app after any `force_charge` or `force_charge_stop`, or avoid those services on days you rely on the slot.
- If you add a forced charge or forced discharge slot in the app, the diagnostics file will show it under `keys_not_written_back`. Attaching it to an issue helps a lot.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
