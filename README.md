<!-- header:begin (generated from project metadata) -->
<div align="center">

<img src="custom_components/action_eu_discounter/brand/logo.png" alt="Action" width="320" />

# Action (European Discounter) for Home Assistant

[![HACS · Marketplace](https://img.shields.io/badge/HACS-Marketplace-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&repository=hass-action_eu_discounter-integration&category=integration)
[![Minimum Home Assistant](https://img.shields.io/badge/HA-%E2%89%A5%202025.8-03a9f4?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![Tests](https://img.shields.io/badge/tests-32%20passing-157F71)](tests/)
[![License MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Buy me a Beer](https://img.shields.io/badge/Support-Buy%20me%20a%20B̶e̶e̶r̶-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/seb5594)
[![PayPal](https://img.shields.io/badge/Support-PayPal-0070BA?logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=QMQPNRENXDN26)

</div>
<!-- header:end -->

🇬🇧 English · [🇩🇪 Deutsch](README.de.md)

[![action.com API](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/api_status_badge.json)](.github/api_status.json)

> **⚠️ Disclaimer / Unofficial project.** This integration is **not** affiliated with,
> sponsored by, or endorsed by Action. All Action trademarks, logos and brand names
> remain the sole property of Action. See [`DISCLAIMER.md`](DISCLAIMER.md) for the full
> legal notice.

---

🛒 **Bring Europe's favourite non-food discounter into Home Assistant.** This integration
turns the public catalog of [action.com](https://www.action.com/) into first-class HA
entities: weekly deals, new arrivals, seasonal moments ("Momente"), product recalls, the
nearest stores on your map — and **personalized alerts** for you, your partner, your
parents or anyone else you want to keep informed.

## ✨ Highlights

- 🌍 **20 European markets** auto-detected from your `zone.home`, HA country and timezone
  (`de-de`, `de-at`, `de-ch`, `nl-nl`, `nl-be`, `fr-fr`, `fr-be`, `fr-ch`, `fr-lu`,
  `es-es`, `pt-pt`, `it-it`, `it-ch`, `pl-pl`, `cz-cs`, `sk-sk`, `hr-hr`, `sl-si`,
  `ro-ro`, `bg-bg`).
- 🗺️ **Nearest stores on the map** — Action publishes its full ~3 700-store European
  network as a single coordinate dataset; we pick the nearest ones around your home via
  Haversine, with a one-click Google-Maps directions link.
- 🏷️ **Weekly deals, 🆕 new arrivals, 🎄 moments, ⚠️ product recalls** — all
  language-agnostic, works for every market without hardcoded German slugs.
- 👨‍👩‍👧 **Multi-profile alerts:** one Action account per config entry, but **as many
  alert profiles as you like** (one per person). Each profile has its own nickname,
  optional `person` binding, keywords, category watch list — and its own **custom
  notification channel**: any HA service with Jinja `{{ title }}` / `{{ message }}`
  templating. Perfect for pinging a partner, a parent or a family chat whenever something
  interesting shows up.
- 🧾 **Receipt search ("Bonsuche")** for logged-in customers: find the purchase date of
  any item by keyword / article code / EAN — invaluable for warranty & exchange lookups.
- ❤️ **API health badge** — a weekly GitHub Actions workflow runs our parsers against
  the live site; the [action.com API](#) badge above shows the date of the last green
  run. If Action changes their markup, you (and I) see it immediately.

## 📦 Installation

### Via HACS (recommended)

1. HACS → ⋮ → **Custom repositories** → paste this repository URL, category
   **Integration**.
2. Install **Action (European Discounter)**, then restart Home Assistant.
3. **Settings → Devices & services → Add integration → Action Discounter**.

### Manually

Copy `custom_components/action_eu_discounter/` to your HA `config/custom_components/`
folder and restart.

## 🚀 Quick start

The guided setup takes under a minute:

1. **🛒 Pick your storefront.** Pre-selected from your HA `zone.home`, country and time
   zone — change it only if the pre-selection is wrong.
2. **🔐 Account choice.** You can skip the login entirely — **all public features**
   (store map, deals, new arrivals, recalls, per-profile alerts) work **without** an
   Action account. Only receipt search and favorites need one.
3. **🔑 Guided sign-in (optional).** Action's web login is reCAPTCHA-protected, so HA
   can't log in for you — but it can **reuse the session from your own browser**:
   - **📱 From your phone (easiest, no developer tools):** open the one-tap
     [login helper page](https://seb5594.github.io/hass-action_eu_discounter-integration/login-helper/),
     save the *Copy Action cookie* button as a bookmark, sign in to action.com, tap
     the bookmark — the cookie lands in your clipboard. Paste it into HA. Done.
   - **💻 From your computer (alternative):** Open `https://www.action.com/<market>/anmelden/`,
     sign in, then **Developer Tools → Application → Cookies → `https://www.action.com`** → copy every
     `name=value` pair joined with `; ` → paste into the integration form.
   - 💡 When the cookie eventually expires, use **Options → Replace session cookie**.
4. **📍 Store search.** Set a search radius (default 25 km) and how many stores to plot.
5. **👤 Profiles.** Add one profile per person (see below).

## 👨‍👩‍👧 Multi-profile alerts

A profile is anyone you want to be notified for. You can have as many as you like, and
**a profile does not need a Home Assistant person entity** — a plain nickname is enough
(ideal for family members or friends who don't use HA).

Each profile has:

| Field | Purpose |
| --- | --- |
| ✨ **Nickname** | Label used in sensor names ("Partner", "Alex", "Mum", …) |
| 🏠 **HA person** *(optional)* | Bind to an existing `person.*` entity |
| 🔎 **Keywords** | Comma-separated list, matched case-insensitively against title / code / EAN / category name |
| 🗂️ **Categories** | Category slugs (`multimedia`, `essen--trinken`, …) or their display names |
| 🆕 **Watch new arrivals** / 🏷️ **Watch weekly deals** | Toggle per source |
| 📅 **Deal scope** | Current week only, or current + next week (next week comes from the Action app and remains an experimental hook) |
| 📣 **Notification service** *(optional)* | ANY Home Assistant service: `notify.mobile_app_alex`, `script.notify_partner`, `telegram_bot.send_message`, `notify.family_group`, … |
| ⚙️ **Notification data template** *(YAML, optional)* | Freeform YAML sent as the service call's payload. Two variables are always available: `{{ title }}` and `{{ message }}` |

### 📨 Template variables in your notification channel

The integration renders the matches once and exposes the result as variables to your
YAML data template:

| Variable | Shape | Use it when |
| --- | --- | --- |
| `{{ title }}` | plain string | every channel (headline / push title) |
| `{{ message }}` | plain multi-line text, **one line per match with the action.com URL appended** (`• Smarte Deckenleuchte [3226886] (new) — https://www.action.com/de-de/p/3226886/…`) | SMS, push, e-mail, generic notify services |
| `{{ markdown }}` | same list as `[Title](url)` inline links | Telegram, Discord, Matrix, Slack |
| `{{ matches }}` | list of dicts (`title`, `url`, `article_code`, `kind`, `android_intent_url`) | custom Jinja layouts |
| `{{ match_count }}` | integer | thresholds, logic |

Every product URL is a plain `https://www.action.com/{hreflang}/p/{code}/{slug}/` link.
That **is** already a smart link: Action publishes an [Android App Links manifest](https://www.action.com/.well-known/assetlinks.json)
(package `com.action.consumerapp`) and an [iOS Universal Links manifest](https://www.action.com/.well-known/apple-app-site-association),
so the same URL opens the **Action app on phones when installed** and the **browser
everywhere else** — no custom scheme needed. For the rare case where an Android
messenger hijacks the link and never forwards it to the app, each match also carries an
explicit `android_intent_url` fallback.

### 💡 Example: notify your partner about Stitch / Grinch / learning products

Profile fields:

- **Nickname:** `Partner`
- **Keywords:** `Stich, Grinch, Lern`
- **Categories:** `spielzeug, hobby`
- **Notification service:** `script.notify_partner`
- **Notification data template:**

  ```yaml
  title: "Neue Action-Treffer für dich 💙 ({{ match_count }})"
  message: "{{ message }}"
  data:
    tag: action-partner
    priority: high
    # Telegram / Discord / Matrix: use the Markdown variant instead so titles are clickable.
    # message: "{{ markdown }}"
  ```

That's it. Whenever a relevant product appears in the catalog cycle, the integration
fires `script.notify_partner` with the rendered title, the match digest as `message`
(every product line is clickable on the receiver's phone and opens the Action app),
plus whatever you added to `data:`. Combine it with the bundled automation blueprint
([`blueprints/automation/action_notify_profile.yaml`](blueprints/automation/action_notify_profile.yaml))
to trigger a notification only on *new* matches.

## 📡 Entities & services

Per config entry you get:

- `sensor.action_weekly_deals` · `sensor.action_new_arrivals` · `sensor.action_product_recalls`
- `sensor.action_nearest_store` (distance in km) + `sensor.action_api_health` (last
  successful fetch timestamp, consecutive-failure counter)
- `binary_sensor.action_product_recall_active` · `binary_sensor.action_weekly_deal_changeover`
- Per profile: `sensor.action_matches_<slug>` + `binary_sensor.action_alert_<slug>`
- `geo_location.*` markers for every nearby store on your HA map

Services:

| Service | Description |
| --- | --- |
| `action_eu_discounter.refresh_data` | Force a refresh of deals, new arrivals, recalls and stores |
| `action_eu_discounter.notify_profile` | Dispatch a profile's current matches through its notification channel (`profile_id` + optional `force`) |
| `action_eu_discounter.receipt_search` | Search digital receipts by keyword / article code / EAN (requires account) |

Also included: a [receipt-search script blueprint](blueprints/script/action_receipt_search.yaml)
and a [profile-notify automation blueprint](blueprints/automation/action_notify_profile.yaml).

## 🏗️ Architecture

Clean 4-layer architecture — the domain core has zero framework dependencies and is fully
unit-tested without Home Assistant:

1. **Presentation** (`custom_components/action_eu_discounter/*.py`) — lifecycle, config
   flow, coordinator, platforms, services.
2. **Application** (`application/use_cases.py`) — orchestrates gateways + domain services.
3. **Domain** (`domain/`) — pure Python models, services (weekly-deal calendar,
   Haversine, match engine, receipt filter, digest renderer).
4. **Infrastructure** (`infrastructure/`) — `aiohttp` transport, locale registry (20
   markets + geo-reverse), Next.js App Router flight-payload parser, gateways for
   catalog / stores / recalls / auth.

See [`AGENT.md`](AGENT.md) for the verified data map (which endpoints are used, how the
flight payload is decoded, which parts are deliberately left as documented stubs).

## 🧪 Development

```bash
pip install -e ".[dev]"
pytest                                   # pure domain + parser tests
ruff check custom_components tests       # lint
python -I tests/live_api_validation.py   # run live checks against action.com
```

## 🙏 Acknowledgements

The `custom_components/action_eu_discounter/brand/logo*.png` wordmark is Action's own
official logo, used solely for nominative identification as permitted by EU trademark
law — see [`DISCLAIMER.md`](DISCLAIMER.md).

## 📝 License

[MIT](LICENSE) — the integration code is free as in beer 🍻 (ironically, since Action
has really cheap beer 😉).
