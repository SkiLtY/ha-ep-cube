## 🏷️ EP Cube Integration v1.8.6 — A clearer message when Predbat isn't reporting

> **TL;DR** — if Predbat has crashed or hasn't come back after a Home Assistant restart, the force services used to say "Predbat is controlling this cube", which sent you looking in the wrong place. They now say Predbat isn't reporting and to check it's running. Thanks to @stromberg-kingdom for the suggestion.

### ✨ Improved

- **Clearer refusal when Predbat isn't reporting** ([#28](https://github.com/SkiLtY/ha-ep-cube/issues/28)). If `switch.predbat_set_read_only` is missing, `unavailable` or `unknown`, the message now says Predbat isn't reporting its state and to check the Predbat add-on is running (restart it if not). When Predbat is present and in control, the message is the same as before, without the "has not reported its state yet" hedge.

### ⚠️ Worth knowing

- **Nothing about the guard itself changes.** The force services are still refused in both cases, so nothing writes to the cube while Predbat's state is unknown.

### 📦 Upgrading

Update via HACS and restart Home Assistant. No settings change.

### ☕ Support

If this saves you the hours, consider [tossing a ko-fi in the tank](https://ko-fi.com/SkiLtY). Thanks!

---

*Not affiliated with or endorsed by Canadian Solar or EP Cube.*
