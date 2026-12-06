## 🏷️ EP Cube Integration v1.8.7 — No more blocking-call warning from Download diagnostics

> **TL;DR** — downloading diagnostics from the device page made Home Assistant log a "detected blocking call to open" warning naming this integration. It was harmless, but it's gone now.

### 🐛 Fixed

- **Blocking-call warning on Download diagnostics.** The diagnostics file reported the integration's version by reading `manifest.json` from disk inside Home Assistant's event loop. It now asks Home Assistant for the version instead, so nothing is read from disk and the warning no longer appears. The diagnostics content is unchanged.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
