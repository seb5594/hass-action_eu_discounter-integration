<!-- header:begin (generated from project metadata) -->
<h1 align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/custom_components/action_eu_discounter/brand/logo@2x.png" alt="Action.com (European Non-Food-Discounter)" width="128" height="128">
  <br>
  Action.com (European Non-Food-Discounter)
</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&amp;repository=hass-action_eu_discounter-integration&amp;category=integration"><img src="https://img.shields.io/static/v1?label=HACS%20%C2%B7%20Marketplace&amp;message=Add%20integration&amp;color=41BDF5&amp;logo=homeassistantcommunitystore&amp;logoColor=white&amp;style=for-the-badge" alt="HACS · Marketplace" height="28"></a>
  <img src="https://img.shields.io/static/v1?label=home%20assistant&amp;message=%E2%89%A5%202023.12.0&amp;color=1877A5&amp;style=for-the-badge" alt="home assistant" height="28"><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/releases/tag/2026.12.23.1"><img src="https://img.shields.io/static/v1?label=integration%20version&amp;message=2026.12.23.1&amp;color=1877A5&amp;style=for-the-badge" alt="integration version" height="28"></a>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/releases"><img src="https://img.shields.io/github/downloads/seb5594/hass-action_eu_discounter-integration/2026.12.23.1/total?label=downloads&amp;color=1877A5&amp;style=for-the-badge" alt="downloads" height="28"></a><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/seb5594/hass-action_eu_discounter-integration/ci.yml?branch=main&amp;label=checks&amp;style=flat" alt="checks" height="20"></a>
  <img src="https://img.shields.io/static/v1?label=tests&amp;message=177%20passed&amp;color=2F855A&amp;style=flat" alt="tests" height="20">
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration/issues"><img src="https://img.shields.io/github/issues/seb5594/hass-action_eu_discounter-integration?label=issues&amp;style=flat" alt="issues" height="20"></a><br>
  <a href="https://paypal.me/seb5594"><img src="https://img.shields.io/static/v1?label=Support&amp;message=PayPal&amp;color=0070BA&amp;logo=paypal&amp;logoColor=white&amp;style=for-the-badge" alt="PayPal" height="24"></a>
  <a href="https://buymeacoffee.com/seb5594"><img src="https://raw.githubusercontent.com/seb5594/Home-Assistant-Apps/473dc258f963096745aac327df54950eb9b59066/.github/assets/support-beer.svg" alt="Buy me a beer" height="24"></a><br>
  <a href="https://github.com/seb5594/hass-action_eu_discounter-integration#license"><img src="https://img.shields.io/github/license/seb5594/hass-action_eu_discounter-integration?label=license&amp;style=flat" alt="license" height="20"></a>
</p>
<!-- header:end -->

🇬🇧 English · [🇩🇪 Deutsch](README.de.md)

[![action.com API](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/api_status_badge.json)](.github/api_status.json)

> **⚠️ Disclaimer / Unofficial project.** This integration is **not** affiliated with,
> sponsored by, or endorsed by Action.com. All Action.com trademarks, logos and brand names
> remain the sole property of Action.com. See [`DISCLAIMER.md`](DISCLAIMER.md) for the full
> legal notice.

---

🛒 **Bring Europe's favourite non-food discounter into Home Assistant.** This integration
turns the public catalog of [action.com](https://www.action.com/) into first-class HA
entities: weekly deals, new arrivals, seasonal moments ("Momente"), product recalls, the
nearest stores on your map — and **personalized alerts** for you, your partner, your
parents or anyone else you want to keep informed.

<p align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/sidebar-offers-desktop.png" alt="Action.com sidebar with this week's offers" width="600">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/sidebar-new-arrivals-phone-dark.png" alt="New arrivals on a phone with a dark theme" width="186">
</p>

## ✨ Highlights

- 🌍 **20 European markets** auto-detected from your `zone.home`, HA country and timezone
  (`de-de`, `de-at`, `de-ch`, `nl-nl`, `nl-be`, `fr-fr`, `fr-be`, `fr-ch`, `fr-lu`,
  `es-es`, `pt-pt`, `it-it`, `it-ch`, `pl-pl`, `cz-cs`, `sk-sk`, `hr-hr`, `sl-si`,
  `ro-ro`, `bg-bg`).
- 🗺️ **Nearest stores on the map** — Action.com publishes its full ~3 700-store European
  network as a single coordinate dataset; we pick the nearest ones around your home via
  Haversine, with a one-click Google-Maps directions link.
- 🏷️ **Weekly deals, 🆕 new arrivals, 🎄 moments, ⚠️ product recalls** — all
  language-agnostic, works for every market without hardcoded German slugs.
- 💶 **Complete lists with prices:** every page of the deals and new-arrivals listings,
  each product with photo, short description, price, unit price and — for offers — the
  regular price and the saving. Offers that only the leaflet lists are completed with
  one storefront search.
- 👨‍👩‍👧 **Multi-profile alerts:** one Action.com account per config entry, but **as many
  alert profiles as you like** (one per person). Each profile has its own nickname,
  optional `person` binding, keywords, category watch list — and its own **custom
  notification channel**: any HA service with Jinja `{{ title }}` / `{{ message }}`
  templating. Perfect for pinging a partner, a parent or a family chat whenever something
  interesting shows up.
- 🧾 **Receipt search ("Bonsuche")** for logged-in customers: find the purchase date of
  any item by keyword / article code / EAN — invaluable for warranty & exchange lookups.
- ❤️ **API health badge** — a weekly GitHub Actions workflow runs our parsers against
  the live site; the [action.com API](#) badge above shows the date of the last green
  run. If Action.com changes their markup, you (and I) see it immediately.


Store details: When Action.com does not supply a unique store URL, only public store coordinates (not the Home zone) are sent to Overpass for a cached lookup. Address and hours may originate from [OpenStreetMap](https://www.openstreetmap.org/copyright); missing data is not fabricated. Data © OpenStreetMap contributors.

## 📦 Installation

### Home Assistant Marketplace (2026.11 and later)

1. Open **Settings → Marketplace → Add from link** and enter
   `https://github.com/seb5594/hass-action_eu_discounter-integration`.
   Connect GitHub when prompted. Select **Integration** if asked for the type.
2. Open **Action.com (European Non-Food-Discounter)** in Marketplace and select **Install** or
   **Update**. The Marketplace downloads the release asset itself.
3. Restart Home Assistant when prompted. For a first installation, go to
   **Settings → Devices & services → Add integration → Action.com (European Non-Food-Discounter)**.

On earlier Home Assistant versions with HACS, use **HACS → Custom repositories**,
add the same URL with the **Integration** category, and install it there.

### Manually

Download `action_eu_discounter.zip` from the [release page](https://github.com/seb5594/hass-action_eu_discounter-integration/releases/latest).
Extract its contents into `config/custom_components/action_eu_discounter/` so
`manifest.json` is directly inside that folder, then restart Home Assistant.

## 🔐 Two ways to sign in to your Action.com account

Every path verifies the session against Action.com's receipt API before saving. Direct sign-in credentials and rotated session cookies are kept in Home Assistant's private integration storage so the integration can sign in again after a Core restart. They are not written into the config entry or its options; cookie rotation therefore does not trigger a config-entry reload. Session-cookie logins use Action.com's refresh endpoint when the session contains a refresh token.

| Path | Best for | What it uses |
| --- | --- | --- |
| 🔐 **Direct sign-in** *(default)* | Any install, including Core, Container, Supervisor and the Home Assistant Companion App | HTTPS POST to `/api/auth/login`; credentials stay in private HA storage for startup sign-in. |
| 🍪 **Session cookie** *(expert)* | Scripted / headless workflows | Paste a cookie you captured yourself. |

## 🚀 Quick start

The guided setup takes under a minute:

1. **🛒 Pick your storefront.** Pre-selected from your HA `zone.home`, country and time
   zone — change it only if the pre-selection is wrong.
2. **🔐 Account choice.** You can skip the login entirely — **all public features**
   (store map, deals, new arrivals, recalls, per-profile alerts) work **without** an
   Action.com account. Only receipt search and favorites need one.
3. **🔑 Sign in (optional).** Choose **Direct sign-in** or **Session cookie**. [Set up the login](#sign-in-on-actioncom).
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
| 🔎 **Keywords** | Added as individual chips and matched case-insensitively against title / brand / description / code / EAN |
| 🗂️ **Categories** | The config flow and sidebar panel show one expandable, scrollable tree of main and subcategories. Selecting a main category selects all descendants; each subcategory can be refined individually. |
| 🆕 **Watch new arrivals** / 🏷️ **Watch weekly deals** | Toggle per source |
| 📅 **Deal scope** | Choose the current week, next week or both in the alert. In the **Offers** tab, switch between weeks. Counts reflect your profile, search and category filters. |
| 📣 **Notification service** *(optional)* | ANY Home Assistant service: `notify.mobile_app_alex`, `script.notify_partner`, `telegram_bot.send_message`, `notify.family_group`, … |
| ⚙️ **Notification data** *(optional)* | Fields are rendered with HA Jinja before the action runs. Available variables: `{{ title }}`, `{{ message }}`, `{{ markdown }}`, `{{ matches }}` |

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
That **is** already a smart link: Action.com publishes an [Android App Links manifest](https://www.action.com/.well-known/assetlinks.json)
(package `com.action.consumerapp`) and an [iOS Universal Links manifest](https://www.action.com/.well-known/apple-app-site-association),
so the same URL opens the **Action.com app on phones when installed** and the **browser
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
  title: "Neue Action.com-Treffer für dich 💙 ({{ match_count }})"
  message: "{{ message }}"
  data:
    tag: action-partner
    priority: high
    # Telegram / Discord / Matrix: use the Markdown variant instead so titles are clickable.
    # message: "{{ markdown }}"
  ```

That's it. Whenever a relevant product appears in the catalog cycle, the integration
fires `script.notify_partner` with the rendered title, the match digest as `message`
(every product line is clickable on the receiver's phone and opens the Action.com app),
plus whatever you added to `data:`. Combine it with the bundled automation blueprint
([`blueprints/automation/action_notify_profile.yaml`](blueprints/automation/action_notify_profile.yaml))
to trigger a notification only on *new* matches.

Custom actions also render nested Jinja expressions before execution. A notify service
that expects `title` and `message` can use (the expressions are rendered instead of
being sent as literal text):

```yaml
title: "*{{ title }}*"
message: "{{ message }}"
```

## 📡 Entities & services

Per config entry you get:

- `sensor.action_weekly_deals` · `sensor.action_new_arrivals` · `sensor.action_product_recalls`
- `sensor.action_nearest_store` (distance in km) + `sensor.action_api_health` (last
  successful fetch timestamp, consecutive-failure counter)
- `binary_sensor.action_product_recall_active` · `binary_sensor.action_weekly_deal_changeover`
- Per profile: `sensor.action_matches_<slug>` + `binary_sensor.action_alert_<slug>`
- `geo_location.*` markers for every nearby store on your HA map

The deals and new-arrivals sensors list the first 25 products (title, article number,
link, price, regular price, photo) in their `items` attribute. This preview changes with
every update and is therefore not written to the recorder history.

Services:

| Service | Description |
| --- | --- |
| `action_eu_discounter.refresh_data` | Force a refresh of deals, new arrivals, recalls and stores |
| `action_eu_discounter.notify_profile` | Dispatch a profile's current matches through its notification channel (`profile_id` + optional `force`) |
| `action_eu_discounter.receipt_search` | Search digital receipts by keyword / article code / EAN (requires account) |
| `action_eu_discounter.receipt_original` | Return one selected receipt’s official Action.com data and QR payload to the embedded card view |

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

**Network use per update (every 6 hours):** all pages of the weekly-deals listing (about
7) and the new-arrivals listing (about 10), roughly 70 KB each compressed; one request per
leaflet while Action.com has not republished it; and one storefront search for the few
offers that only the leaflet lists (repeated at most once a day). Product detail pages are
never opened.

See [`AGENT.md`](AGENT.md) for the verified data map (which endpoints are used, how the
flight payload is decoded, which parts are deliberately left as documented stubs).

The integration supports Home Assistant Core 2023.12 and newer (three years of Core
releases as of December 2026), including Core, Container and Supervisor installations.

## 🧪 Development

```bash
pip install -e ".[dev]" -r requirements-dev.txt
pytest                                   # domain, parser, and Home Assistant setup tests
ruff check custom_components tests       # lint
python -I tests/live_api_validation.py   # run live checks against action.com
```

## 🙏 Acknowledgements

The `custom_components/action_eu_discounter/brand/logo*.png` wordmark is Action.com's own
official logo, used solely for nominative identification as permitted by EU trademark
law — see [`DISCLAIMER.md`](DISCLAIMER.md).

## 📝 License

[MIT](LICENSE) — the integration code is free as in beer 🍻 (ironically, since Action.com
has really cheap beer 😉).

## 🧭 Action.com sidebar

The integration adds a shared **Action.com** panel to the Home Assistant sidebar by default. Its checkbox is under **Settings → Devices & services → Action.com → Options → Settings** and starts enabled for both new and existing entries. The panel combines every enabled, loaded storefront; you can turn it off per entry. The panel and receipt access are restricted to Home Assistant administrators.

The **New arrivals** and **Offers** tabs use the catalog's actual new-arrival and weekly-deal flags. Offers are grouped into current and next week with their validity dates. Every card shows the photo, the short description (size, contents, variants) and the price; offers also show the regular price and the saving. Search, sorting by name, price or biggest saving and — when a product alert watches categories — a category filter help find products. On phones the products are shown in two columns. With a dark theme the photos sit on a dimmed plate instead of a bright white area. The header shows when the catalog was last updated; **⟳** refreshes it. **All** and the product-alert tabs show which products match each profile; a tab uses the nickname, or the linked Home Assistant person's display name when no nickname is set.

Use **Manage product alerts** to add, edit or remove profiles in the panel. Search terms are maintained as chips. Category selection uses a nested tree: checking a main category selects all descendants, and individual subcategories can then be checked or cleared. Partially selected branches show an indeterminate state. Each profile can be paused and resumed without deleting its settings. The optional **Show matches in panel** switch keeps matching products visible even while notifications are paused. Notification actions remain configurable in the config-entry options.

The **Receipts** tab remains available for a loaded storefront even while signed out or before the local database contains receipts. Its list scrolls without pagination and sorts newest first; each row shows the purchase time printed on the receipt and the store. On phones a tap opens the receipt across the full width and **← All receipts** returns to the list. Receipt search streams matches while the remaining receipts are scanned asynchronously. Receipt details use the original Action.com receipt data and include a link to the Action app for verification. **Clear receipt database** is available inside this tab and deletes only the integration's local SQLite receipt archives; it does not change receipts in the Action.com account.

<p align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/offers-phone.gif" alt="Switching between this and next week's offers and sorting by the biggest saving" width="280">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/receipts-phone.gif" alt="Opening a receipt on a phone, scrolling to its QR code and going back to the list" width="280">
</p>
<p align="center"><sub>Products come from the public Action.com catalog; the receipts are made up for these recordings.</sub></p>

## Lovelace cards

Both cards are registered automatically by the integration when Home Assistant starts. No manual dashboard resource is required. Reload the browser or Companion App after updating; choose an Action.com card in the card picker, or use YAML:

The picker names are **Action.com Non-Food-Discounter · Weekly deals** and **Action.com Non-Food-Discounter · Receipts** (localized to the Home Assistant language). The weekly-deals card groups products by offer week, shows availability dates and leaflet links, prices with regular price and saving, and supports text search, sorting by name, price or saving, and responsive grid/list layouts. Receipt search loads summaries first, then checks product details asynchronously in batches of three; matches and progress appear while the rest of the archive is still being scanned. Receipt rows show the first three products by default. Each position uses two lines: `quantity × description`, then the article number underneath, with Action.com’s line price aligned on the right. **Details** expands the receipt; **Collapse** hides it again. When supplied by Action.com, the card also shows the store address and purchase time, receipt number, subtotal, payment method, VAT breakdown, return period and warranty.

**Show original receipt** opens an embedded, receipt-only view using the selected receipt’s official `ReceiptDetails` response. It creates the QR code from Action.com’s supplied `qrCode` payload and uses the official `barcodeBase64Svg` as the barcode fallback. The SQLite archive stores the individual receipt record and its searchable summary, never the surrounding Action.com page, menus, ads or tracking markup. Receipt JSON uses lightweight zlib compression when it reduces storage. Newly viewed receipt details are retained for two years and are available to later searches even after Action.com removes older receipts from the account. **Clear receipt database** deletes local archives only; receipts in the Action.com account remain. The QR popup uses a bright background and requests fullscreen and a screen wake lock when the browser permits; web pages cannot force a device’s hardware brightness.

<p align="center"><img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/weekly-deals-card.png" alt="Weekly deals card on a dashboard" width="390"></p>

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

Optional and **off by default**: enable **Create zones for nearby stores** in the integration settings to mirror the nearby stores as native Home Assistant `zone.*` entries (75 m, active, store icon) within the configured radius and store limit. Because the zones are active, people can show up as being at an Action store and zone triggers can fire, so only turn it on if you want that. The geolocation entities are available either way. The integration updates and removes only its own unmodified zones; an empty upstream result preserves existing zones. Turning the option off again, or removing the integration, deletes those zones; zones you edited yourself are kept.

### Sign in on action.com

1. In the Companion App, open **Settings → Devices & services → Action.com → Reconfigure**, or add the integration.
2. Select **Direct sign-in** and enter your Action.com email address and password. Home Assistant sends one HTTPS POST to Action.com's `/api/auth/login` endpoint.
3. Home Assistant saves the session only after verifying access to the digital receipt API.

The config entry does not store your password; it is kept in private Home Assistant storage for automatic sign-in after restarts. If Action.com changes the login flow or the password changes, use **Reconfigure** to update it.

### Session cookie

Sign in on the Action.com website. In the browser developer tools, open **Network** and
copy the **Cookie** request header from an authenticated request to `www.action.com`.
Choose **Session cookie** during setup or under **Reconfigure**. Home Assistant verifies
access to receipts before saving the cookie.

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
