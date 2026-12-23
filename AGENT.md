# AGENT.md — Project Specification & Handoff Guide

This document preserves every requirement, architectural constraint, verified domain
fact, and pending reverse-engineering task for the next developer or AI agent continuing
the **Action.com Non-Food-Discounter** Home Assistant HACS integration
(`custom_components/action_eu_discounter`).

> Status legend used throughout: ✅ implemented & verified · 🟡 partially implemented ·
> ⛔ prepared branch / stub (needs an account, a key, or app-traffic analysis).

---

## 1. Strict Language & Clean Code Rules

- **Home Assistant compatibility:** Support Home Assistant Core 2023.12.0 and newer, covering the three-year Core range as of December 2026. Preserve fallbacks for `ConfigEntry.runtime_data`, background-task scheduling, static frontend paths, and private `Store` construction where Core APIs differ. Python 3.11 is the minimum runtime.

- **User-facing conversation:** Always reply to the repository owner in **German**.
- **Repository contents:** Every identifier, file name, folder name, comment, docstring,
  translation key, `README.md`, and `AGENT.md` MUST be strictly in **English**. User-facing
  README files are available in English (`README.md`) and German (`README.de.md`).
- **Versioning / branches:** Feature branches follow `feature/FEATURENAME`. App versioning
  uses `YYYY.MM.DD[.BUILD]` (first build of a day omits the `.BUILD` suffix; the second is
  `.1`, etc.). Never add AI/assistant attribution to commits, PRs, or the contributor list.
- **Legal:** Unofficial community project. The Action wordmark under `brand/logo*.png` is
  used for nominative identification only. See [`DISCLAIMER.md`](DISCLAIMER.md) - keep
  that file in sync with any brand change.
- **Architecture:** Strictly preserve the **4-Layer Clean Architecture**:
  1. **Presentation:** `custom_components/action_eu_discounter/*.py` (HA entities,
     coordinator, config flow, services). Never put scraping or HTTP logic here.
  2. **Application:** `application/use_cases.py`. Orchestrates gateways and domain services.
  3. **Domain:** `domain/`. Pure Python only — ZERO imports from `homeassistant`,
     `aiohttp`, or `bs4`.
  4. **Infrastructure:** `infrastructure/`. Implements `domain.interfaces` protocols for
     HTTP transport, locale resolution, HTML/flight-payload parsing, the store locator,
     and authenticated account actions.
- **Testability rule (important):** All *pure parsing logic* lives in
  `infrastructure/html_discovery.py` and `infrastructure/locale_registry.py`, which import
  **only** `bs4` + stdlib (no `aiohttp`, no `homeassistant`). The gateway classes are thin
  async wrappers around those functions. This lets the whole parser surface be unit-tested
  without Home Assistant or network access (see `tests/conftest.py`).

---

## 2. Verified Technical Data Map (how the website actually works)

This section is the core of the handoff. It was captured by inspecting live
`https://www.action.com/de-de/` responses. Adapt all of it across locales — never hardcode
`de-de` wording.

### 2.0 Frontend framework — ⚠️ correction to earlier assumptions
Action's storefront is a **Next.js App Router (RSC)** application. It does **NOT** ship a
`__NEXT_DATA__` blob. Structured data arrives two ways, both parsed in `html_discovery.py`:

- **Server-rendered DOM** — product cards, recall cards, navigation links are real HTML
  elements (parse with BeautifulSoup; rely on `data-testid` attributes).
- **React "flight" payload** — streamed via `self.__next_f.push([...])` `<script>` tags.
  `extract_flight_payload()` decodes/concatenates these chunks (using
  `json.JSONDecoder.raw_decode`, which also unescapes `\"`), yielding one searchable text
  blob. The full store coordinate list lives here (not in the DOM).

`extract_next_data()` is retained only as a backward-compat shim for mixed builds.

### 2.1 Multi-Country `hrefLang` Localization (20 markets) — ✅
- Root entry point: `https://www.action.com/` · base pattern:
  `https://www.action.com/{hrefLang}/` (lowercase).
- 20 verified markets (see `infrastructure/locale_registry.py` `_MARKETS`):
  `cs-cz, de-at, de-ch, de-de, es-es, fr-be, fr-ch, fr-fr, fr-lu, it-ch, it-it, nl-be,
  nl-nl, pl-pl, pt-pt, ro-ro, sk-sk, hr-hr, sl-si, bg-bg`.
- **Note:** `robots.txt` currently lists only **19** `language-sitemap.xml` entries —
  `bg-bg` is absent (newest market; monitor whether it gains a sitemap / full assortment).
- Languages overlap across markets (`de-*`, `fr-*`, `nl-*`, `it-*`) but assortments,
  prices, and store networks differ per country. Always persist the exact `hrefLang`.
- **Auto-detection priority** (`resolve_hreflang_from_context`): ✅
  1. HA `zone.home` coordinates → European country bounding boxes
     (disambiguated by `hass.config.country` in border areas).
  2. HA Core `country` + `language`.
  3. HA Core `time_zone` (IANA → country).
  4. Manual selection in `ConfigFlow`.

### 2.2 Weekly Deals Schedule — ✅ (current week) · ⛔ (next week)
- Promotions run **Wednesday → Tuesday**; website rolls over around **Tuesday ~19:30**
  local time for the next Wednesday. Computed in `domain.services.compute_weekly_deal_window`.
- Source: `/{hreflang}/wochenangebote/` — about 146 offers on ~7 pages (23 per page, see
  §2.3 pagination). The public Publitas leaflet adds the offers that are not listed online
  (about 16 per week) and next week's offers; the app GraphQL `GetWeekdealsPage` supplies
  the official offer dates, which are applied to every listed offer.
- Leaflet hotspots carried no `photoUrls` in December 2026 (66/66 current, 16/16 next);
  the storefront search fills these photos. Hotspot SKUs can have 6 digits.
- **Website vs. app gap:** only the **current** week is on the website; **next week** is
  exposed only in the Action mobile app (`com.action.consumerapp`). The
  `current_and_next_week` scope therefore triggers
  `ActionWebCatalogGateway._fetch_next_week_deals_app_branch` (⛔ stub) — implement once the
  app's upcoming-deals endpoint is known, and set `ProductItem.deal_week_scope="next_week"`.

### 2.3 Assortment Segmentation — ✅
- **Product categories:** URL pattern `/{hreflang}/c/{slug}/`. A single path segment after
  `/c/` = a top-level category. The 15 `de-de` top-level slugs (names from nav flight data):
  `wohnen (Wohnen), kuche (Küche), haushalt (Haushalt), schule--buro (Schule & Büro),
  hobby (Hobby), baumarkt (Baumarkt), spielzeug (Spielzeug), garten (Garten),
  reisen (Reisen), pflege (Pflege), essen--trinken (Essen & Trinken), multimedia (Multimedia),
  mode (Mode), sport (Sport), haustiere (Haustiere)`.
  Note the slug encoding: `&`/spaces collapse to `--` (`schule--buro`, `essen--trinken`).
  A full category list (319 for `de-de`, incl. sub-categories) is also at
  `/{hreflang}/category-sitemap.xml`.
- **New arrivals:** `/{hreflang}/neu/` (about 10 pages). ✅
- **Weekly deals:** `/{hreflang}/wochenangebote/` (about 7 pages). ✅
- **Pagination:** listings show about 24 products per page and link the next page with
  `<link rel="next" href=".../?page=N"/>`; the last page has none, an out-of-range page
  answers 307. `parse_next_page_url` accepts only `?page=N` of the same path,
  `_fetch_listing` follows it sequentially (cap `MAX_LISTING_PAGES = 15`). When a
  follow-up page fails, the last complete list is returned unless page 1 changed (weekly
  changeover), so product alerts never see products disappear and come back.
- **Moments (seasonal):** URL pattern `/{hreflang}/moment/{slug}/` (e.g. `weihnachten`,
  `halloween`, `kaltes-wetter`, `black-friday`, `basics`, `tiefstpreise`). Discovered from
  nav links; generalized in the domain as `MomentCollection`. ✅
- **Product objects (primary source):** every listing streams one `{"product":{...}}`
  object per card in the flight payload: `code`, `href`, `title`, `description`
  (`"250 ml | Verschiedene Varianten"` — facts, **not a category**), `image` (bare
  Cloudinary id), `brand`, `isNew`, `isDeal` and
  `price{currencyCode, current{amount, formatted}, original{amount}, unitInfo{formatted}}`.
  `parse_flight_products` maps them; `original` becomes `regular_price` only when it is
  higher than the current price, `unitInfo` becomes `unit_price` unless it only repeats
  the price (`"3,99 €/st"`). A `"product"` value can also be a `"$..."` string reference;
  such entries are skipped. About 3 ms per page instead of 60 ms for the DOM parser.
- **Product cards (fallback):** `data-testid="product-card"` → `product-card-link`
  (`href="/{hreflang}/p/{code}/{slug}/"`), `product-card-title`,
  `product-card-description`, `product-card-image`, `product-card-price-whole` /
  `-fractional`. `parse_listing_products` uses them only when no product objects exist.
  ⚠️ **The article code is the FIRST path segment after `/p/`** — `PRODUCT_PATH_RE`.
  Codes have 7 digits; long-running articles still use 6 (`208008` Zenker Springform),
  see `ARTICLE_CODE_PATTERN`.
- ✅ **Prices are online:** current price, regular price during an offer and unit price
  come with every listed product. Do not fabricate prices that are not listed.
- **Photos:** `https://asset.action.com/image/upload/t_digital_product_image/w_{W}/{id}.webp`
  works for every id (also numeric ids such as `28183420`). `card_image_url` stores the
  640 px variant (≈ 47 KB instead of ≈ 183 KB for the website's 1920 px); the frontends
  offer 256/640 px via `srcset`.
- ⚠️ **Product detail pages are blocked for non-browser clients:** `/{hl}/p/...` answers
  HTTP 403 with a Cloudflare managed challenge ("Just a moment..."). Never fetch them.
- **Storefront search:** `/{hl}/search/?q=CODE+CODE+...` is not challenged and returns the
  same product objects for several article numbers in one request (verified with 16 codes
  in de-de, nl-nl, fr-fr, pl-pl, it-it). `_search_products` asks for at most 20 codes per
  request and caches each answer (also "not found") for 24 h. It completes offers that
  only the leaflet lists: photo, description, brand, EAN, URL, and the regular price
  (today's price for next week's offers). Unit prices are copied only when the prices
  match.

### 2.4 Product Recalls ("Wichtige Produktinformationen") — ✅
- Footer link; `de-de` path `/de-de/kundendienstseite/wichtige-produktinformation/`.
  Discovered language-agnostically (link text & slug differ per market).
- No RSS/JSON feed. Each recall is a `data-testid="product-recall-warning"` card holding:
  product name & brand, 7-digit Action article code, sales period, EAN-13, batch number OR
  best-before date, and a PDF link on `asset.action.com`.
- Field **labels are localized** (`Produktname und Marke`, `Verkaufszeitraum`, …), so
  values are recovered label-agnostically: article code from the **PDF filename**
  (`..._{code}_DE_...pdf` / `...-{code}-...`) and the body text; EAN-13 from the body.
  (`parse_recall_cards`). TODO(next-entity): optionally parse localized labels to also fill
  `sales_period` and `batch_or_best_before` (currently left `None`).

### 2.4a Multi-Profile Alerts & Custom Notification Channels — ✅
- One Action **account** per config entry, but **N alert profiles** per entry.
- Each profile carries: `profile_id` (slug), `nickname`, optional `person_entity_id`,
  `keywords` tuple, `categories` tuple, scope flags, and an optional
  `NotificationChannel`. A profile needs **nickname OR person**, never both required —
  profiles are perfectly usable for people with no HA account.
- `NotificationChannel` wires any HA service (`notify.*`, `script.*`, `telegram_bot.*`,
  …) with a YAML `data_template`. Template variables injected:
  - `{{ title }}` — digest title ("Action alert for Partner · Germany")
  - `{{ message }}` — plain multi-line text, **every match line ends with the action.com
    URL** so the recipient can tap it directly
  - `{{ markdown }}` — same list as `[Title](url)` links for Markdown-aware channels
  - `{{ matches }}` — structured tuple of dicts (`title`, `url`, `article_code`, `kind`,
    `android_intent_url`) for custom layouts
  - `{{ match_count }}` — integer
- **Product URL is already the smart link.** Verified: Action publishes an Android App
  Links manifest at `/.well-known/assetlinks.json` (package `com.action.consumerapp`)
  and iOS Universal Links at `/.well-known/apple-app-site-association` (team
  `J7UJY46V6B`, with explicit `/{hreflang}/p/*` paths). A plain
  `https://www.action.com/…` link therefore opens the native app on phones when
  installed and the browser otherwise - no custom scheme is required. The
  `domain.services.build_android_intent_url()` helper exists only as a rare-edge fallback
  (e.g. for a messenger that hijacks the https URL and never forwards it).
- Dispatcher: `action_eu_discounter.notify_profile` resolves `profile_id` → profile →
  channel, renders the templates via `homeassistant.helpers.template.Template`, then
  calls the target service. A profile with no channel raises `HomeAssistantError`; a
  profile with zero current matches is silently skipped unless `force: true`.
- Rendering helper: `domain.services.render_match_digest` builds the default
  `(title, message)` digest. Pure Python, unit-tested, 10-item preview with
  `… and N more` tail.
- Bundled blueprints: `blueprints/script/action_receipt_search.yaml` and
  `blueprints/automation/action_notify_profile.yaml` (fires on sensor-state change).

### 2.4b API Health & Live Validation — ✅
- Runtime: `ActionDataUpdateCoordinator` tracks `last_successful_fetch`,
  `last_failure_reason` and `consecutive_failures`; exposed as
  `sensor.action_api_health`.
- CI: `.github/workflows/api_validation.yml` runs `tests/live_api_validation.py` weekly
  (and on changes to the parser modules). On success it rewrites
  `.github/api_status.json` (full detail) and `.github/api_status_badge.json` (Shields
  endpoint shape). The README's *action.com API* badge reads the endpoint JSON, so the
  last successful UTC date is visible at a glance; drift turns it red.

### 2.5 Store Locator (no account) — ✅ coordinates · 🟡 detail enrichment
- Source: `/{hreflang}/laden/`. The flight payload embeds the **entire European store
  network** (~3700 stores) as a lightweight array:
  `{"id","geoLocation":{"lat","long"},"initialOpeningDate","permanentlyClosedDate"}`.
  `parse_store_coordinates` returns all of them; permanently-closed stores are flagged and
  dropped by the gateway. Per-store country is derived from coordinates
  (`country_for_coordinates`) so cross-border stores keep their own country.
- Nearest stores are selected by `domain.services.sort_stores_by_distance` (Haversine,
  radius + limit). `geo_location` plots them on the HA map with a Google-Maps directions URL.
- Native `zone.*` entries for those stores (`store_zones.py`) are **opt-in** via
  `enable_store_zones` in the config/options settings step (default `False`, HACS review).
  The zones are active, so they change `person` states and fire zone triggers. When the
  option is off, setup removes previously created, unmodified zones instead of syncing.
- 🟡 **Detail gap:** the coordinate array has **no name/address/opening hours**, and the
  numeric `id` has **no public URL mapping** (`/{hreflang}/laden/{id}/` → 404). Full details
  live on each store's detail page `/{hreflang}/laden/{store-slug}/` as a **JSON-LD `Store`**
  object (`name`, `address`, `geo`, 7-day `openingHours`; the detail page also exposes the
  numeric `storeId`). A full list of detail URLs is in `/{hreflang}/store-sitemap.xml`.
  TODO(next-entity): enrich the nearest N stores by cross-referencing coordinates against
  the store-sitemap detail pages → fill `street/postal_code/city/opening_hours`
  (`ActionWebStoreGateway._fetch_stores_via_api_branch`).
- Action does NOT publish per-store stock levels.

### Authentication methods

Setup and reconfiguration expose only two account methods:

1. **Direct sign-in** — the integration sends the supplied email address and password in
   one HTTPS POST to Action's `/api/auth/login` endpoint and verifies receipt access. The
   password is persisted in Home Assistant private integration storage (not config-entry
   data/options) so startup can sign in again after a Core restart. Rotated session cookies
   are saved in that private store as well; do not call `async_update_entry()` to persist
   them, because its update listener reloads the config entry and can create a setup loop.
2. **Session cookie** — the user signs in on the official Action website and pastes the
   authenticated `Cookie` request header. The integration verifies receipt access before
   saving it and uses Action.com's refresh endpoint when refresh-token cookies are present.

The config flow intentionally does not depend on a Chromium add-on, a managed browser
worker, Dynamic Browser Helper, Home Assistant OS, or Supervisor. If Action requires an
interactive check for a direct request, the user can use the session-cookie method.

### 2.5a Smartphone-friendly cookie login helper — ✅
- Static HTML page at `docs/login-helper/` deployed by `.github/workflows/pages.yml` to
  GitHub Pages: `https://seb5594.github.io/hass-action_eu_discounter-integration/login-helper/`.
- Hosts a self-contained bookmarklet (`javascript:…`) that reads `document.cookie` and
  writes it to the clipboard (falls back to a native `prompt()` long-press copy).
- Platform-aware: shows iOS Safari and Android Chrome specific install steps based on the
  viewer's user agent.
- No backend, no analytics, no third-party scripts — the cookie never leaves the viewer's
  device. The config_flow login step's description now links to this page as the
  recommended path; developer-tools instructions are kept as the computer-only fallback.

### 2.6 Authenticated "My Action" & Receipt Search ("Bonsuche") — ✅
- `de-de` routes include login `/de-de/anmelden/`, hub `/de-de/mein-action/`, favorites
  `/de-de/favoriten/`, and digital receipt details at
  `/de-de/mein-action/meine-kassenbons/details/?receiptId={receiptId}`.
- The saved Action.com page bundles expose the actual `ReceiptList` and `ReceiptDetails`
  GraphQL operations. `ReceiptDetails` includes receipt number, store/address, return period,
  formatted subtotal/discount/VAT totals, total quantity, QR payload (`qrCode`), barcode SVG
  fallback (`barcodeBase64Svg`), customer card (`membershipId`), line-item
  `totalPriceFormat`, payment methods and warranty years. Do not infer line totals
  from quantity when Action supplies `totalPriceFormat`; retain its sign and locale format.
- Search first retrieves summaries, then fetches item details asynchronously in batches.
  The expanded detail request mirrors the `ReceiptDetails` GraphQL selection captured in the
  supplied December 6, 2026 browser bundle. The website renders a QR from its `qrCode` payload
  and uses `barcodeBase64Svg` as the barcode fallback; preserve both behaviors. Mask
  `membershipId` before returning or persisting it. The same bundle sends `x-client-version`
  `1.353`; keep the integration header in sync with the captured client and log operation,
  version and safe GraphQL errors when a request fails.
- **Receipt-only archive:** each receipt detail read during a search or opened in the card
  is stored in a per-config-entry SQLite file
  under `.storage/`. The record contains a searchable summary and a whitelist of fields from
  exactly one `receipt` object (`id`, date, store, line items, prices/tax, payment, returns,
  warranty, QR and masked customer card). Receipt JSON uses zlib level-1 compression when it
  reduces the stored size and remains readable from older plain-JSON rows. Unexpected
  response fields are discarded. No Action.com HTML document,
  site header, navigation, advertising, scripts or tracking resources are stored. Entries
  older than two years are pruned on archive initialization; the database is removed when
  the config entry is removed.
- `receipt_original` returns the selected receipt's official data and QR payload to the
  embedded Home Assistant card. The UI displays only that receipt in a print-style panel;
  it does not navigate to the complete Action.com page. The receipt is sourced from the
  authenticated `ReceiptDetails` response, not reconstructed from catalog data.
- Receipt services are administrator-only and data is never exposed through sensor
  attributes. The local archive allows searches and detail viewing after Action.com removes
  older receipts from the account.

---

## 3. Useful Endpoints & Patterns (quick reference)

| Purpose | URL / selector | Notes |
|---|---|---|
| Homepage / nav / categories | `/{hl}/` | nav flight data → 15 top-level `/c/{slug}/` + names |
| New arrivals | `/{hl}/neu/` | flight `{"product":…}` objects, `rel="next"` pagination |
| Weekly deals (current) | `/{hl}/wochenangebote/` | flight `{"product":…}` objects, `rel="next"` pagination |
| Search by article numbers | `/{hl}/search/?q=CODE+CODE` | same product objects, several codes per request |
| Moments | `/{hl}/moment/{slug}/` | seasonal collections |
| Product detail | `/{hl}/p/{code}/{slug}/` | code = first segment; Cloudflare challenge, do not fetch |
| Recalls | footer link (localized) | `product-recall-warning` cards + `asset.action.com` PDFs |
| Stores (all coords) | `/{hl}/laden/` | flight `"stores":[...]`, ~3700 EU-wide |
| Store detail | `/{hl}/laden/{slug}/` | JSON-LD `Store` (name/address/geo/hours) |
| Sitemaps | `/{hl}/language-sitemap.xml` | → category / product / store / misc / content sitemaps |
| Search backend | Algolia index `Production_products_{hl}` | needs App-ID + public Search-Only key from JS bundle |

---

## 4. Pending Tasks for the Next Entity

1. 🟡 **Receipt HTML provenance:** the uploaded archive contains page assets but no `.html`,
   `.htm`, or `.mhtml` receipt documents. If the owner later needs pixel-identical upstream
   print markup, obtain a sanitized single-receipt HTML fixture (remove cookies and account
   identifiers) before implementing fragment extraction. The captured bundle does expose the
   receipt component structure and its exact GraphQL field selection, but not the rendered
   receipt DOM. Current storage intentionally keeps only official receipt data and does not
   claim to archive the Action.com website page.
2. 🟡 **Store detail enrichment:** resolve nearest coordinates through the store sitemap to
   fill street/address/opening hours as described in §2.5.
3. ⛔ **Next-week deals:** locate the Action mobile-app upcoming-deals endpoint and populate
   `_fetch_next_week_deals_app_branch` once the app contract is known.
4. ⛔ **Algolia search branch (optional):** verify the public key and `Production_products_*`
   index before relying on it; keep SSR parsing as the fallback.
5. 🟡 **Recall label parsing:** fill `sales_period` and `batch_or_best_before` from localized
   recall card labels.
6. **Marketplace catalog polish:** confirm `brand/icon.png`, `brand/logo.png`, manifest
   metadata and release assets before catalog submission.
7. 🟡 **Category membership:** category pages are filtered client-side by Algolia; the
   server ignores `?categories=`. `enrich_categories` therefore only knows the first page
   (~24 products) of each category a product alert watches, so category alerts and the
   panel's category filter stay incomplete. A complete solution needs the Algolia index
   (item 4) or crawling every category page (100+ pages for large categories, not done).

## 5. Development & Testing

```bash
pip install -e ".[dev]" -r requirements-dev.txt
pytest                 # pure domain/parser + mocked Home Assistant setup tests
ruff check custom_components tests
```

The Home Assistant setup tests exercise config-entry creation, login, platform setup,
and the temporary first-refresh failure path without making live Action.com requests.
Parser tests run against **trimmed real responses** captured from `action.com` under
`tests/fixtures/` — keep them in sync when the markup changes. When updating a parser,
re-capture a fixture rather than hand-editing it, so tests keep verifying reality.

---

## Current sidebar/image hand-off (2026-12-16)

This section records the latest fixes and the remaining operational checks. Do not put
Action.com cookies, passwords, OAuth tokens, receipt payloads, or personal data in Git.

### Latest fixes

- The optional aggregated HA sidebar panel is called Action.com and aggregates all
  enabled entries. Its versioned custom element and module URL prevent Home Assistant's
  persistent browser custom-element registry from reusing an older panel class.
- The panel now uses `hass.callApi` when available and an authenticated same-origin
  REST `fetch` fallback when an older HA frontend attaches `hass` before `callApi`.
  The fallback forwards the HA access token when the frontend exposes it.
- A `POST action=panel_ready` handshake is logged when the browser actually mounts the
  panel. The expected sequence after a reload is:
  `Registering Action.com sidebar panel`, `sidebar panel client connected`, then
  `GET action=bootstrap`. The bootstrap payload contains diagnostics counts.
- The sidebar and Lovelace offers refresh buttons request a normal coordinator refresh
  plus an explicit missing-image repair. Since 2026.12.23 the repair asks the storefront
  search (bypassing its cache); product detail pages are challenge-protected and no
  longer queried.
- Product article numbers are rendered without a leading `#`. The German
  `Auf Action.com ansehen` link is shortened to `Action.com ↗`.
- The product-alert category field presents parents and children together in one
  expandable, scrollable checkbox tree (new profiles start empty). Parent selections
  include all descendants; individual subcategories can be selected by expanding a branch.
- Product-alert editors reuse category nodes from the active coordinator snapshot before
  requesting the sitemap. This keeps edit flows populated when Action's sitemap is
  temporarily unavailable; failed or empty fetches are not cached as an empty result.
- Home Assistant passes a serialized selector map to the custom category element. The
  stable element unwraps its selector config before reading `options`; the tag is independent of release dates.
  An empty option set shows a retry hint instead of a blank box.
- `show_in_panel` is an explicit per-profile option. A paused alert can therefore keep
  matching products visible in the panel without attempting notification delivery. Legacy
  profiles default to the safe hidden state until the option is enabled.
- The receipt archive clear action is intentionally scoped to the Kassenbons tab; the
  global panel header only contains refresh and the centered Action.com brand.
- The next-week preview branch uses Home Assistant's asynchronous time-zone resolver
  before computing its Berlin-local offer window; avoid synchronous `ZoneInfo` reads in
  coroutine code.
- The category tree preserves its scroll offset and expanded branches across rerenders and
  re-created selector elements sharing the same form configuration. Mobile list scrolling uses
  native momentum and dynamic viewport height, and edge gestures can continue the outer
  form's scroll.
- The category frontend registers current and recent selector names to survive mixed
  Python/frontend reload states during upgrades.
- The unused browser-login modules (`browser_helper.py`, `infrastructure/browser_login.py`,
  `browser_capture.py`, `bookmarklet_proxy.py`, `native_chromium.py`,
  `website_session.py`) and the `webhook` manifest dependency were removed after the
  HACS review. Do not reintroduce a Chromium launcher or webhook handler.
- Version `2026.12.23.1` is synchronized in `manifest.json`, `version.py`,
  frontend cache-busting URLs, and regression tests.
- `AGENT.md` is the hand-off for all historical requirements, architecture rules,
  receipt/archive work, config-flow/product-alert work, sidebar work, release policy,
  and outstanding verification tasks.

### Verification checklist

Run:

```text
node --check custom_components/action_eu_discounter/frontend/action-panel.js
node --check custom_components/action_eu_discounter/frontend/action-cards.js
.venv/bin/python -m pytest -q
PYTHONPATH=/tmp/action-engine-release/.scripts .venv/bin/python \
  /tmp/action-engine-release/.scripts/package_integration.py --check
```

Before every push, rebase because the repository may add a README badge commit:
`git fetch origin main && git rebase origin/main && git push`. Confirm the highest
numeric GitHub release is marked `Latest`.

After installing the new release in Home Assistant, open the sidebar once and verify
the three log lines above. If registration appears without the client handshake, the
browser is still serving a cached panel module; hard-refresh the HA frontend once and
inspect the browser console for `[Action.com panel] starting bootstrap`.

### Known operational warnings

- `No notification-enabled Companion App device belongs to this person` is a routing
  configuration warning, not a catalogue failure. Configure a mobile-app notify target
  or a custom notification action for that profile.
- Action.com can change its receipt GraphQL schema. Receipt failures must fall back to
  the local SQLite archive and must not hide public catalogue tabs.
- Public weekly leaflet data can be available while the private account session is
  expired. Do not hide current/next public offers solely because receipts need login.
- Never log complete cookies, authorization headers, passwords, receipt QR payloads, or
  full archived HTML.

## Listing prices and photos hand-off (2026-12-23)

Trigger: offers in the panel had photos only sometimes, and new arrivals showed no price.

Root causes (verified live on 2026-12-23, de-de):

- Only page 1 of each listing was read: 23 of 146 offers and 24 of 222 new arrivals.
  The rest of the current offers came from the leaflet, which carried no photos.
- The DOM parser ignored the price that every card shows, and stored the product
  description as `category_name` (shown as a fake category chip and sort key).
- The photo repair fetched product detail pages, which answer with a Cloudflare challenge.
- 6-digit article numbers were rejected, so `Zenker Springform` (208008) was missing and
  a leaflet item without code was shown twice.

Changes in 2026.12.23:

- `ProductItem` gained `description`, `brand`, `regular_price`, `unit_price`;
  `category_name` was removed (it only ever held the description). The panel API and the
  `weekly_deals_list` service expose the new fields; the sensor previews add price,
  regular price and photo and are excluded from the recorder (`_unrecorded_attributes`).
- Listings are read completely from the flight product objects (§2.3). Leaflet products
  are reused while the publication's `cacheToken` is unchanged (1 instead of ~20 requests
  per leaflet and poll). Offers that only the leaflet lists are completed by one cached
  storefront search. Keyword alerts also match brand and description.
- Panel and Lovelace card: fixed photo area with placeholder, 256/640 px `srcset`, regular
  price struck through, saving badge, unit price, description line, sort by biggest
  saving, category filter only when products carry category data, one refresh button,
  singular/plural storefront count, last update time, two product columns on phones,
  long compound words wrap instead of being clipped.

Measured result: 222/222 new arrivals and 161/161 current offers with price and photo,
16/16 next-week offers with photo; first poll ~9 s, later polls ~5 s; about 70 KB per
listing page compressed; parsing ~3 ms per page in the event loop.

Release policy learned on 2026-12-23: the shared `hass-workflows` engine in `ci.yml` creates
the tag and the GitHub release by itself when a push to `main` carries a new manifest
version. Pushing to `main` with a version bump is the release; no manual tag is needed.

## Receipts on phones, dark themes and receipt times (2026.12.23.1)

- Receipts view on phones (`max-width: 700px`, `COMPACT_LAYOUT` in the panel): the list
  and the selected receipt are shown one after the other, both in the page flow. The old
  inner scroll boxes used `overscroll-behavior: contain`, which swallowed every swipe, so
  the page could not be scrolled. Phones no longer preselect the newest receipt;
  **← All receipts** returns to the list and scrolls back to the receipt that was open.
  A detail answer that arrives after another receipt was chosen is ignored.
- Receipt list times: `dateTime` from the receipt API does not reliably carry store time
  (a receipt printed "um 14:38" in December came with 13:38). `purchase_time` now prefers
  the clock time printed in `dateTimeFormat`, converts timestamps with an offset to
  Home Assistant's time zone, and archived rows are corrected when they are read.
- Dark themes: panel and Lovelace cards set a `dark-theme` host attribute from
  `hass.themes.darkMode`. Product photos have transparent (sometimes white) backgrounds
  and many products are nearly black, so they stay on a light plate, inset and dimmed,
  with `mix-blend-mode: multiply` blending white backgrounds into it.
- Hover effects are wrapped in `@media(hover:hover)`; touch screens kept them stuck after
  a tap (a product title stayed highlighted after opening it).
- Receipt table columns are aligned with child selectors; the old descendant selectors
  right-aligned the article number under the quantity column.

