# Action Discounter for Home Assistant (HACS)

A modular, 4-layer Home Assistant custom integration for the European non-food discount retailer **Action** (`action.com`).

## Features

- **Multi-Country `hrefLang` Support (20 European Markets):** Automatically resolves and persists the exact `hrefLang` storefront (`de-de`, `de-at`, `de-ch`, `nl-nl`, `nl-be`, `fr-fr`, etc.) from your Home Assistant `home` zone coordinates, core country/language, time zone, or manual selection.
- **Nearest Store Localization (`geo_location`):** Plots the nearest Action stores (selected from Action's full European store coordinate set via Haversine distance) relative to `zone.home` directly as markers on the Home Assistant Map, each with a directions link.
- **Multi-User Assortment & Deal Watchers (`1..n` `person` entities):** Configure individual `person` profiles with custom keywords (e.g., `lsc`, `smart`, `battletron`, `durstloescher`), product categories, and deal scope (`current_week` or `current_and_next_week`).
- **Wednesday-to-Tuesday Promo Lifecycle:** Tracks weekly deal periods starting Wednesday and the Tuesday 19:30 changeover window.
- **Product Recalls (Important Product Information):** Language-agnostic discovery and tracking of recall notices (article code, EAN, batch/best-before date, PDF notice).
- **Authenticated Features (Prepared Branching Logic):**
  - Customer login (`My Action`) with session-cookie and credential/reCAPTCHA branching stubs.
  - Customer favorites list synchronization.
  - **Digital Receipt Search Service & Script Blueprint:** Search digital receipts by product keyword or article number and receive matching purchase dates, stores, and totals via Home Assistant `SupportsResponse.ONLY`.

## 4-Layer Clean Architecture

1. **Presentation (`custom_components/action_eu_discounter/`):** Home Assistant lifecycle, `ConfigFlow`/`OptionsFlow`, `DataUpdateCoordinator`, `geo_location`, `sensor`, `binary_sensor`, and `services`.
2. **Application (`application/`):** Framework-agnostic use cases orchestrating domain rules and infrastructure gateways.
3. **Domain (`domain/`):** Pure Python models, gateway protocols, Haversine distance, weekly deal window calculator, product matcher, and receipt search engine.
4. **Infrastructure (`infrastructure/`):** `aiohttp` transport, 20-locale registry, generalized HTML discovery, and gateway adapters for catalog/deals, stores, recalls, and authenticated account endpoints.

## Installation via HACS

1. Add this repository as a custom repository in HACS (Category: **Integration**).
2. Install **Action Discounter** and restart Home Assistant.
3. Add the integration via **Settings -> Devices & Services -> Add Integration**.
4. Optionally import `blueprints/script/action_receipt_search.yaml` to create a UI-friendly receipt search script.

## Development & Testing

~~~bash
pip install -e ".[dev]"
pytest
ruff check custom_components tests
~~~
