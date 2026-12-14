## 🏷️ EP Cube Integration v1.8.8 — Predbat charges no longer stop early when the plan changes

> **TL;DR** — if Predbat changed its plan partway through an overnight charge, the integration could end the charge at the old plan's end time and leave the battery part-full. It now checks Predbat's latest plan before ending a charge, and carries on if the plan still wants it.

### 🐛 Fixed

- **Charge stopped early after Predbat replanned.** Predbat sends `charge_start` once per charge window and doesn't repeat it while the window is unchanged. When its plan had a pause partway through the night, the integration set the charge to end at that pause; if Predbat then replanned without the pause, no new call came and the charge stopped anyway. On one night this left the battery at 54% instead of 100%.

  Now, when a charge started from Predbat's plan reaches its end, the integration reads the plan again. If Predbat is in control and the plan still charges now, the charge carries on to the plan's latest end and target, and the log says `charge end: Predbat's plan still charges now - carrying on until …`. If the plan no longer charges, Predbat is in read-only mode, or the plan can't be read, the cube returns to its normal mode as before. Charges you start yourself with `ep_cube.force_charge` are not affected.

  Tested on a real cube: a charge set to end at 02:30 carried on to 05:30 and reached 99%.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
