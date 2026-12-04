<!-- header:begin (generated from project metadata) -->
<h1 align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/custom_components/action_eu_discounter/brand/logo@2x.png" alt="Action (European Discounter)" width="128" height="128">
  <br>
  Action (European Discounter)
</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&amp;repository=hass-action_eu_discounter-integration&amp;category=integration"><img src="https://img.shields.io/static/v1?label=HACS%20%C2%B7%20Marketplace&amp;message=Add%20integration&amp;color=41BDF5&amp;logo=homeassistantcommunitystore&amp;logoColor=white&amp;style=for-the-badge" alt="HACS · Marketplace" height="28"></a>
  <img src="https://img.shields.io/static/v1?label=home%20assistant&amp;message=%E2%89%A5%202025.8.0&amp;color=1877A5&amp;style=for-the-badge" alt="home assistant" height="28"><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/releases/tag/2026.12.04"><img src="https://img.shields.io/static/v1?label=integration%20version&amp;message=2026.12.04&amp;color=1877A5&amp;style=for-the-badge" alt="integration version" height="28"></a>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/releases"><img src="https://img.shields.io/github/downloads/seb5594/hass-action_eu_discounter-integration/2026.12.04/total?label=downloads&amp;color=1877A5&amp;style=for-the-badge" alt="downloads" height="28"></a><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/seb5594/hass-action_eu_discounter-integration/ci.yml?branch=main&amp;label=checks&amp;style=flat" alt="checks" height="20"></a>
  <img src="https://img.shields.io/static/v1?label=tests&amp;message=138%20passed&amp;color=2F855A&amp;style=flat" alt="tests" height="20">
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/issues"><img src="https://img.shields.io/github/issues/seb5594/hass-action_eu_discounter-integration?label=issues&amp;style=flat" alt="issues" height="20"></a><br>
  <a href="https://paypal.me/seb5594"><img src="https://img.shields.io/static/v1?label=Support&amp;message=PayPal&amp;color=0070BA&amp;logo=paypal&amp;logoColor=white&amp;style=for-the-badge" alt="PayPal" height="24"></a>
  <a href="https://buymeacoffee.com/seb5594"><img src="https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg" alt="Buy me a beer" height="24"></a><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration#license"><img src="https://img.shields.io/github/license/seb5594/hass-action_eu_discounter-integration?label=license&amp;style=flat" alt="license" height="20"></a>
</p>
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


Store details: When Action does not supply a unique store URL, only public store coordinates (not the Home zone) are sent to Overpass for a cached lookup. Address and hours may originate from [OpenStreetMap](https://www.openstreetmap.org/copyright); missing data is not fabricated. Data © OpenStreetMap contributors.

## 📦 Installation

### Home Assistant Marketplace (2026.11 and later)

1. Open **Settings → Marketplace → Add from link** and enter
   `https://github.com/seb5594/hass-action_eu_discounter-integration`.
   Connect GitHub when prompted. Select **Integration** if asked for the type.
2. Open **Action (European Discounter)** in Marketplace and select **Install** or
   **Update**. The Marketplace downloads the release asset itself.
3. Restart Home Assistant when prompted. For a first installation, go to
   **Settings → Devices & services → Add integration → Action (European Discounter)**.

On earlier Home Assistant versions with HACS, use **HACS → Custom repositories**,
add the same URL with the **Integration** category, and install it there.

### Manually

Download `action_eu_discounter.zip` from the [release page](https://github.com/seb5594/hass-action_eu_discounter-integration/releases/latest).
Extract its contents into `config/custom_components/action_eu_discounter/` so
`manifest.json` is directly inside that folder, then restart Home Assistant.

## 🔐 Four ways to sign in to your Action account

Every path verifies the resulting session against Action's localized account hub
before saving. **Your password is never stored in Home Assistant.**

| Path | Best for | What it uses |
| --- | --- | --- |
| 🔐 **Direct sign-in** *(new, default)* | Any install, including Core, Container, Supervisor, Home Assistant Companion App | A single HTTPS POST to `/api/auth/login`. No worker, no browser. Completes in under 3 s when credentials are valid. |
| 🪄 **Open in my own browser** *(new)* | Phones, anyone who prefers not to type the password in HA | Uses Dynamic Browser Helper v2: you sign in on the Action site in your own browser, tap a per-request bookmarklet, and the session cookie round-trips back through a same-origin HA URL. Works great in the Companion App. |
| 💻 **Managed browser worker** | Home Assistant OS / Supervisor with the Chromium add-on, or Dynamic Browser Helper worker companion | Drives a real browser against the localized Action form. Still available for installations where the direct POST is blocked. |
| 🍪 **Session cookie** *(expert)* | Scripted / headless workflows | Paste a cookie you captured yourself. |

**Automatic fallback:** when the direct sign-in hits Action's invisible reCAPTCHA
challenge (HTTP 403 or `LOGIN_ERROR_RECAPTCHA`), the config flow jumps straight to the
browser-capture path if Dynamic Browser Helper v2 is installed.

## 🚀 Quick start

The guided setup takes under a minute:

1. **🛒 Pick your storefront.** Pre-selected from your HA `zone.home`, country and time
   zone — change it only if the pre-selection is wrong.
2. **🔐 Account choice.** You can skip the login entirely — **all public features**
   (store map, deals, new arrivals, recalls, per-profile alerts) work **without** an
   Action account. Only receipt search and favorites need one.
3. **🔑 Sign in (optional).** Choose **Sign in with email and password**. [Set up the website login](#sign-in-on-actioncom).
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

## Lovelace cards

Both cards are registered automatically by the integration when Home Assistant starts. No manual dashboard resource is required. Reload the browser or Companion App after updating; choose an Action card in the card picker, or use YAML:

```yaml
type: custom:action-weekly-deals-card
layout: grid
show_images: true
page_size: 30
current: true
next: true
```

```yaml
type: custom:action-receipts-card
page_size: 20
max_receipts: 0
```

Set `entry_id` if multiple integration entries are loaded. Private receipts are only accessible to HA administrators and never stored in sensor attributes.

### Native store zones

Nearby stores are also synchronized to native Home Assistant `zone.*` entities (75 m, active, store icon) within the configured radius and store limit. Existing geolocation entities remain available. The integration updates and removes only its own unmodified zones; an empty upstream result preserves existing zones. Zones remain across reloads and are removed on integration removal unless edited by the user.

### Sign in on action.com

1. In the Companion App, open **Settings → Devices & services → Action → Reconfigure**, or add the integration. Select **Sign in with email and password**.
2. When Home Assistant OS asks for a login window, open the repository link in the form. Install and start **Dynamic Browser Helper – Login browser** in the app store. Return to Action setup and continue. This browser works without a separate provider profile.
3. Enter your Action email and password. The integration opens your regional Action website and submits its sign-in form once. If Action needs your input, tap **Open your Action login window** to continue the same session on your phone. Return to setup and submit.

Home Assistant saves the session only after verifying access to the digital receipt API. The config entry does not store your password. Use **Reconfigure** when the session expires.

On Linux, Home Assistant can use an installed Chromium browser for unattended sign-in without an app. Interactive handoff to a phone uses the Login browser app on Home Assistant OS. Existing installations can still use the manual cookie option.

### Action OAuth login with Dynamic Browser Helper

Use [Dynamic Browser Helper](https://github.com/seb5594/hass-dynamic_browser_helper-integration)
on Home Assistant 2025.11.1 or later with a client that Action has approved for the OAuth
authorization-code flow with PKCE S256. The client needs the `openid offline_access` scopes and access to digital receipts.
Register `https://my.home-assistant.io/redirect/oauth` as the callback when My Home Assistant is
enabled. Otherwise register your Home Assistant frontend URL plus `/auth/external/callback`.
Add the issued client ID and secret under **Settings → Devices & services → ⋮ → Application credentials**.

In Dynamic Browser Helper, configure a provider profile with any profile ID,
the caller domain `action_eu_discounter`, and this exact HTTPS start URL:

```text
https://gigya-api.login.action.com/oidc/op/v1.0/4_biN1HflUZMQEQFsg9m60VA/authorize
```

Open the Action setup or **Reconfigure**, choose **Action (OAuth)**, then
choose **Open provider** in the helper panel. Complete sign-in and any verification on Action's
website. Home Assistant resumes the Action flow, verifies digital receipt access and saves the
authorized account. If the attempt expires or you cancel it, reopen setup or reconfiguration
to retry. This method uses the signed OAuth callback and works without Supervisor or a browser add-on.

### Interactive Action login with the Chromium add-on

This route uses the regular Action website and works on Home Assistant installations
with Supervisor. Add the [Mincka add-on repository](https://github.com/mincka/ha-addons)
in the Home Assistant app store and install **Chromium**. In the add-on configuration,
set `CHROMIUM_REMOTE_DEBUGGING` and `WEB_AUTHENTICATION` to `"1"` and set
`WEB_AUTHENTICATION_USERNAME` and `WEB_AUTHENTICATION_PASSWORD` for the add-on.
Keep the remote debugging port disabled under **Network**. Home Assistant uses the
internal add-on address. Start Chromium or restart it after changing its configuration.

Choose **Sign in using the Chromium add-on** when adding Action, or select
**Reconfigure** on an existing entry and choose the same option. Open the add-on in
a new tab and sign in in the new Chromium window. Action handles both the password
and any verification challenge. Return to the Home Assistant dialog and select
**Submit** to authorize and verify access to digital receipts.

Each attempt opens an isolated window for up to 10 minutes. Home Assistant uses the
validated Action session for receipts. If Action expires the session, reconnect through
**Reconfigure**.

### Session cookie

Sign in on the Action website. In the browser developer tools, open **Network** and
copy the **Cookie** request header from an authenticated request to `www.action.com`.
Choose **Use a session cookie** during setup or under **Reconfigure**. Home Assistant
verifies access to receipts before saving the cookie.

Existing OAuth connections can still renew their sessions.

<!-- support:begin (generated, shared text) -->
## Say thanks ☕

I spend a lot of my free time building these projects because I genuinely enjoy turning new Home Assistant ideas into something useful and sharing them with the community. Many of the smart home gadgets I buy end up here sooner or later – preferably local and cloud-free! As much as I enjoy it, there is still a lot of time and work behind each project.

If you like one of my projects or it makes your everyday life a little easier, a GitHub star ⭐, feedback or a hot drink for my next sleepless night would mean a lot to me. Every bit of support keeps me motivated to bring more ideas to life!

[![PayPal](https://img.shields.io/static/v1?label=Support&message=PayPal&color=0070BA&logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/seb5594) [![Buy me a beer](https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg)](https://buymeacoffee.com/seb5594)
<!-- support:end -->

<!-- license:begin (generated from the license file) -->
## License

[![license](https://img.shields.io/static/v1?label=license&message=MIT&color=5B6770&style=flat)](LICENSE)

Published under the [MIT License](LICENSE).
<!-- license:end -->
