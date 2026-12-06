## 🏷️ EP Cube Integration v1.8.5 — Forced charge and discharge slots are no longer deleted

> **TL;DR** — on firmware V1.3.8 you can add *forced charge* and *forced discharge* slots to the Time of Use schedule in the EP Cube app. Until now, any time the integration put the cube back into Time of Use (after `force_charge_stop`, a Backup charge, and so on) it wiped those slots. It now leaves them alone. Thanks to @stromberg-kingdom for the report and for the diagnostics file that made the fix possible.

### 🐛 Fixed

- **Forced slots survive a restore** ([#27](https://github.com/SkiLtY/ha-ep-cube/issues/27)). The integration rewrote the schedule from the off-peak, mid-peak and peak lists only, so a forced slot set in the app disappeared. The forced charge and forced discharge lists are now sent back exactly as the cube reported them.
- **Nothing changes if you have no forced slots.** The lists are only sent when they hold something, so cubes on older firmware, and cubes with no forced slots, get exactly the same request as before.

### ✨ New

- **`forced_periods` on `sensor.ep_cube_tou_schedule`.** Each forced slot is listed with its type (`forced_charge` or `forced_discharge`), which days it covers, start and end, the SoC it stops at, and the power in kW. The sensor's state and its `periods` attribute are unchanged, because a forced slot is not a price band.

### ⚠️ Worth knowing

- **Tested against a real capture, not yet on a real V1.3.8 cube.** The fix is built from a diagnostics file captured on a V1.3.8 cube and passes its tests, but the first live check on such a cube is still to come. If a forced slot still disappears for you, please attach **Download diagnostics** (device page, three-dot menu) to an issue.
- Other fields the integration doesn't write back (`winterProtect`, `chargingLimitSoc`, `sellingEnable` and the nested schedule copies) are left as before, because nothing shows they cause harm. They'll be added if a capture shows otherwise.
- Writing forced slots from Home Assistant is not part of this release.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
