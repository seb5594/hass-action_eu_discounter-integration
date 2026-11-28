# AGENT.md — Project Specification & Handoff Guide

This document preserves every requirement, architectural constraint, verified domain fact, and pending reverse-engineering task for the next developer or AI agent continuing the **Action Discounter** Home Assistant HACS integration (`custom_components/action_eu_discounter`).

## 1. Strict Language & Clean Code Rules

- **User-facing conversation:** Always reply to the repository owner in **German**.
- **Repository contents:** Every identifier, file name, folder name, comment, docstring, translation key (`en.json`), `README.md`, and `AGENT.md` MUST be strictly in **English**.
- **Architecture:** Strictly preserve the **4-Layer Clean Architecture**:
  1. **Presentation:** `custom_components/action_eu_discounter/*.py` (HA entities, coordinator, config flow, services). Never put scraping or HTTP logic here.
  2. **Application:** `custom_components/action_eu_discounter/application/use_cases.py`. Coordinates gateways and domain services.
  3. **Domain:** `custom_components/action_eu_discounter/domain/`. Pure Python only — ZERO imports from `homeassistant`, `aiohttp`, or `bs4`.
  4. **Infrastructure:** `custom_components/action_eu_discounter/infrastructure/`. Implements `domain.interfaces` protocols for HTTP, HTML/Next.js/GraphQL/Algolia parsing, store locator, and authenticated account actions.

## 2. Verified Domain Facts & Functional Requirements

### 2.1 Multi-Country `hrefLang` Localization (20 Markets)
- Root entry point: `https://www.action.com/`
- Base storefront URL pattern: `https://www.action.com/{hrefLang}/` (lowercase in URLs).
- Supported `hrefLang` tags (all 20 verified):
  `cs-cz`, `de-at`, `de-ch`, `de-de`, `es-es`, `fr-be`, `fr-ch`, `fr-fr`, `fr-lu`, `it-ch`, `it-it`, `nl-be`, `nl-nl`, `pl-pl`, `pt-pt`, `ro-ro`, `sk-sk`, `hr-hr`, `sl-si`, `bg-bg`.
- **Important:** Languages overlap across markets (`de-de`, `de-at`, `de-ch`; `fr-be`, `fr-ch`, `fr-fr`, `fr-lu`; `nl-be`, `nl-nl`; `it-ch`, `it-it`), while assortments, prices, and store networks differ per country even within the Eurozone. Always persist and cache the exact `hrefLang` tag.
- **Auto-detection priority:**
  1. Home Assistant `zone.home` coordinates (`latitude`, `longitude`) mapped to European country bounds -> default `hrefLang` (disambiguated via `hass.config.country` and `hass.config.language` in border areas).
  2. Home Assistant Core `hass.config.country` + `hass.config.language`.
  3. Home Assistant Core `hass.config.time_zone` (IANA time zone mapping).
  4. Manual user selection in `ConfigFlow`.

### 2.2 Weekly Deals Schedule
- Weekly promotions run **Wednesday through Tuesday** (e.g., `Promo2026Week47`).
- Transition happens on **Tuesdays around 19:30** local time, when upcoming offers roll over for the following Wednesday.
- **Website vs. Android App gap:** The public website shows the current week's deals and directs users to the mobile app (`com.action.consumerapp`, e.g., `/de-de/app/kommende-wochenangebote/`) for next week's deals. Branching logic for `current_week` vs. `current_and_next_week` is implemented in `domain/services.py` and `infrastructure/catalog_gateway.py`.

### 2.3 Assortment Segmentation (Generalized Across Languages)
Reference structure from `https://www.action.com/de-de/`:
- **Product Categories (`Produkte` dropdown / grid):** 15 top-level categories (`Wohnen`, `Küche`, `Haushalt`, `Schule & Büro`, `Hobby`, `Baumarkt`, `Spielzeug`, `Garten`, `Reisen`, `Pflege`, `Essen & Trinken`, `Multimedia`, `Mode`, `Sport`, `Haustiere`).
- **New Arrivals (`Neu`):** `/de-de/neu/`
- **Weekly Deals (`Wochenangebote`):** `/de-de/wochenangebote/`
- **Moments (`Momente` dropdown):** Seasonal/thematic highlights (e.g., `Superdeals`, `Weihnachten`, `Kaltes wetter`, `Basics`, `Halloween`), generalized in the domain as `MomentCollection` (seasonal products).
- **Critical constraint:** Category names and URL slugs differ in every language. Do NOT hardcode `de-de` slugs; rely on generalized discovery in `infrastructure/html_discovery.py` using the locale's homepage navigation links and Next.js data payloads.

### 2.4 Product Recalls ("Wichtige Produktinformationen")
- Located in the storefront footer (e.g., `/de-de/kundendienstseite/wichtige-produktinformation/`).
- No RSS/Atom/JSON feed exists on the page.
- Standardized fields on recall cards & `asset.action.com` PDFs:
  - Product Name & Brand
  - 7-digit Action Item Code (`product_code`)
  - Sales Period
  - EAN Barcode
  - Batch Number or Best-Before Date
  - Detail / PDF Link
- Generalized footer link discovery MUST work across all locales because both link text and slug vary per language (`wichtige-produktinformation`, `product-recalls`, `terugroepacties`, `rappel`, etc.).

### 2.5 Home Assistant Requirements Without Account
1. **Nearest Stores on HA Map:** Localize nearest stores relative to `zone.home` (`geo_location` platform exposing `source`, `latitude`, `longitude` rounded to 5 decimals, distance in km, and opening hours). Note: Action does NOT publish per-store stock levels.
2. **Multi-User Profiles (`1..n` HA `person` entities):**
   - Each profile binds to a `person.*` entity ID.
   - Configurable keywords (e.g., `lsc`, `smart`, `battletron`, `durstloescher`) and/or product category slugs.
   - Configurable scope: `current_week` vs. `current_and_next_week`.
   - Exposes per-user matched sensors and binary alert sensors for automations/notifications.

### 2.6 Authenticated Requirements ("My Action") & Receipt Search (German: "Bonsuche")
- Reference `de-de` paths:
  - Login: `/de-de/anmelden/` (uses Google reCAPTCHA on the web)
  - Account hub: `/de-de/mein-action/`
  - Favorites: `/de-de/favoriten/`
  - Digital receipts list & detail pages (expandable via "Mehr anzeigen"; lists weekday, date, store location, total; detail view lists items, article numbers, prices).
- **Primary use case ("Bonsuche"):** A purchased item is defective or needs exchange/return (Action requires a receipt; 8-day return window for unused items or statutory warranty for defective items). The user invokes `action_eu_discounter.receipt_search` (or the included HA script blueprint) with a product keyword or article number/EAN and receives a structured list of matching receipt dates (plus store and total) via `SupportsResponse.ONLY`.

## 3. Pending Reverse-Engineering Tasks for the Next Entity

The original HTML dumps (`1.` through `7.`) and 6 PNG screenshots in `Action.com HACS Integration Informationen.zip` could not be inspected in detail during initial scaffolding. Search for the markers in `infrastructure/` labeled `TODO(next-entity)` and complete:

1. **Inspect `1. index.html` & `2. Startseite ...htm`:**
   - Extract exact Next.js `__NEXT_DATA__` JSON structure or React Server Components (RSC) payload and `data-testid` attributes for navigation tabs (`Produkte`, `Neu`, `Wochenangebote`, `Momente`) and footer links (`Wichtige Produktinformationen`).
   - Check `main_*.js` / Turbopack chunks for the Apollo GraphQL endpoint (reported externally as `clientapi.prod.sothelabs.com`) and Algolia App ID / Search-Only API key. If GraphQL/Algolia can be queried directly, switch `catalog_gateway.py` branch `USE_GRAPHQL_OR_ALGOLIA_API` to `True` and keep HTML parsing as fallback.
2. **Inspect `3. Fillialen in der Nähe ...htm`:**
   - Extract the store locator JSON/GraphQL endpoint or embedded store coordinate dataset and opening hours schema.
   - Complete `ActionWebStoreGateway._fetch_stores_via_api_branch` in `infrastructure/store_gateway.py`.
3. **Inspect `4. Account Login ...htm` & `5. Kundenfavoriten ...htm` + `User 'Mein Action'.png`, `Userfavorites.png`:**
   - Identify the authentication mechanism (OIDC/OAuth2/session cookie), login form endpoint, and how reCAPTCHA is enforced (and whether an external session cookie / refresh token or mobile API flow is required in `ConfigFlow`).
   - Implement favorites parsing in `auth_gateway.py`.
4. **Inspect `6. Meine digitalen Kassenbons ...htm` & `7. Meine digitalen Kassenbons Detail ...htm` + `Kassenbons 1.png`, `Kassenbons 2.png`:**
   - Extract the API endpoint or DOM selectors for the receipt list, pagination cursor/offset ("Mehr anzeigen"), and receipt detail line items (item name, 7-digit article number, EAN, quantity, price).
   - Complete `ActionWebAuthGateway.fetch_receipt_summaries` and `fetch_receipt_detail` in `infrastructure/auth_gateway.py`.
5. **Next-Week Deals (Android App API):**
   - Optional: Analyze traffic for `com.action.consumerapp` to locate the endpoint serving next week's deals and populate `ActionWebCatalogGateway._fetch_next_week_deals_app_branch`.
6. **HACS Catalog Polish (`manifest.json` & `brand/`):**
   - Add `custom_components/action_eu_discounter/brand/icon.png` (256x256) and `logo.png`.
   - Select valid Home Assistant integration categories for `manifest.json` before submitting to the HACS default catalog.
   - Replace `OWNER` placeholders in `manifest.json` with the real GitHub username/organization.
