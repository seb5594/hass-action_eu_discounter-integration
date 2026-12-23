"""Guard the panel overlay and responsive filter layout against regressions."""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "action_eu_discounter"
    / "frontend"
)


def test_hidden_receipt_dialog_does_not_block_home_assistant_clicks() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")

    assert "action-receipts-card.modal-host{position:fixed;inset:0" in panel
    assert "z-index:1300;pointer-events:none" in panel
    assert 'this._receiptHost.inert = true' in panel
    assert 'this.classList?.add("modal-open")' in cards
    assert 'this.classList?.remove("modal-open")' in cards
    assert 'if(this.classList?.contains("modal-host"))this.inert=true' in cards


def test_mobile_weekly_offer_filters_use_the_card_width() -> None:
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")

    assert ".deal-filters {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}" in cards
    assert ".deal-filters input {grid-column:1/-1}" in cards


def test_archive_clear_and_brand_icon_are_available_even_when_bootstrap_fails() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    setup = FRONTEND.parent / "__init__.py"

    assert 'src="/action_eu_discounter/brand/icon.png?v=2026.12.23.1"' in panel
    assert 'button(this._clearingReceipts ? this.t.clearingReceipts : this.t.clearReceipts' in panel
    assert 'data-clear-receipts' not in panel
    assert 'dialog.setAttribute("role", "alertdialog")' in panel
    assert 'if (!window.confirm(this.t.clearReceiptsConfirm))' not in panel
    assert '[Action.com panel] failed to clear local receipt archives' in panel
    assert (FRONTEND.parent / "brand" / "icon.png").is_file()
    assert '"/action_eu_discounter/brand/icon.png"' in setup.read_text(encoding="utf-8")


def test_frontend_module_urls_are_versioned_to_bypass_home_assistant_cache() -> None:
    setup = (FRONTEND.parent / "__init__.py").read_text(encoding="utf-8")
    assets = (FRONTEND.parent / "frontend_assets.py").read_text(encoding="utf-8")
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    sidebar = (FRONTEND.parent / "sidebar_panel.py").read_text(encoding="utf-8")
    version = (FRONTEND.parent / "version.py").read_text(encoding="utf-8")

    assert "?v={INTEGRATION_VERSION}" in sidebar
    assert 'cards_url = f"/action_eu_discounter/cards.js?v={INTEGRATION_VERSION}"' in setup
    assert 'category-tree.js?v={INTEGRATION_VERSION}' in assets
    assert 'import "/action_eu_discounter/cards.js?v=2026.12.23.1";' in panel
    assert "INTEGRATION_VERSION = \"2026.12.23.1\"" in version


def test_original_receipt_wordmark_has_intrinsic_size_and_brand_navy_color() -> None:
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")

    # Explicit SVG dimensions prevent browsers from collapsing the logo row,
    # which previously let the branch address paint over the wordmark.
    assert 'svg.setAttribute("width","484")' in cards
    assert 'svg.setAttribute("height","92")' in cards
    assert 'path.setAttribute("fill","#12366b")' in cards
    assert "min-height:34px" in cards


def test_sidebar_panel_uses_ha_api_path_and_exposes_a_native_menu_toggle() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    assert 'const API = "action_eu_discounter/panel";' in panel
    assert 'dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }))' in panel
    assert 'sidebarToggle.dataset.sidebarToggle = ""' in panel


def test_panel_bootstrap_validates_and_logs_diagnostics() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    assert 'if (!payload || typeof payload !== "object" || !Array.isArray(payload.entries))' in panel
    assert 'Action.com panel returned an invalid bootstrap payload.' in panel
    assert 'console.info("[Action.com panel] bootstrap loaded"' in panel
    assert "authenticatedEntries" in panel


def test_panel_bootstrap_waits_for_home_assistant_api_readiness() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    assert "this._scheduleBootstrap();" in panel
    assert "this._hass.callApi || window.fetch" in panel
    assert "restFallback" in panel
    assert 'console.debug("[Action.com panel] starting bootstrap"' in panel
    assert "this._bootstrapWaitAttempts++ >= 40" in panel
    assert "clearTimeout(this._bootstrapTimer)" in panel


def test_panel_uses_a_versioned_custom_element_to_avoid_stale_registry() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    sidebar = (FRONTEND.parent / "sidebar_panel.py").read_text(encoding="utf-8")

    assert 'const PANEL_ELEMENT = "action-com-panel-2026-12-23-1"' in panel
    assert 'PANEL_NAME = f"action-com-panel-{INTEGRATION_VERSION.replace' in sidebar
    assert "Registering Action.com sidebar panel: element=%s module=%s" in sidebar


def test_config_flow_category_selector_is_a_collapsed_scrollable_tree() -> None:
    tree = (FRONTEND / "category-tree.js").read_text(encoding="utf-8")
    selector = (FRONTEND.parent / "category_selector.py").read_text(encoding="utf-8")

    assert 'const CURRENT_SELECTOR_TYPE = "action-category-tree-v2"' in tree
    assert 'class extends HASelectorActionCategoryTree' in tree
    assert "max-height:min(42vh, 360px)" in tree
    assert 'this._expanded = new Set()' in tree
    assert 'this._expanded.has(node.value)' in tree
    assert "@SELECTORS.register(_SELECTOR_TYPE)" in selector


def test_panel_and_cards_use_image_refresh_and_plain_article_numbers() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")

    assert 'refresh_images: refreshImages' in panel
    assert 'this.refresh(false, true)' in panel
    assert 'item.article_code ? `#${item.article_code}`' not in panel
    assert 'refresh_data",{refresh_images:true}' in cards
    assert 'node("span","#"+code' not in cards
    assert 'view:"Action.com ↗"' in cards


def test_panel_has_a_browser_ready_handshake_and_rest_fallback() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    api = (FRONTEND.parent / "panel_api.py").read_text(encoding="utf-8")

    assert 'action: "panel_ready"' in panel
    assert 'action == "panel_ready"' in api
    assert 'credentials: "same-origin"' in panel


def test_panel_get_requests_use_query_parameters_with_hass_call_api() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    assert 'const path = verb === "GET" && query.size ? `${API}?${query}` : API;' in panel
    assert 'this._hass.callApi(verb, path, verb === "GET" ? undefined : params)' in panel


def test_weekly_deal_service_logs_actionable_tracebacks_and_card_logs_request_context() -> None:
    source = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")
    services = (FRONTEND.parent / "services.py").read_text(encoding="utf-8")
    assert 'console.error("[Action.com card] Home Assistant service request failed"' in source
    assert '"Weekly offers request failed for Action.com entry %s"' in (
        services
    )


def test_product_cards_show_prices_photos_and_descriptions() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")
    for source in (panel, cards):
        # Photos are requested in card size instead of the website's 1920 px variant.
        assert "t_digital_product_image" in source
        assert re.search(r"\[256,\s*640\]", source)
        # Offers show the regular price and the saving.
        assert "hasRegularPrice" in source and "savingPercent" in source
        # Action.com descriptions ("250 ml | Verschiedene Farben") are no categories.
        assert "category_name" not in source
    # A product without photo keeps the same card layout.
    assert 'media.append(placeholderIcon())' in panel
    assert 'node("div","🛍️","deal-image-placeholder")' in cards


def test_panel_product_view_has_a_single_refresh_and_counted_storefronts() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    assert 'toolbar.append(button(this.t.refresh' not in panel
    assert "entryCount === 1 ? this.t.shop : this.t.shops" in panel
    assert 'shop: "Ländershop verbunden", shops: "Ländershops verbunden"' in panel
    # The category filter only appears when products carry category data.
    assert "if (categories.size) toolbar.append(categoryFilter);" in panel


def test_phone_receipts_scroll_with_the_page_and_open_one_at_a_time() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    phone_rules = re.search(r"@media\(max-width:700px\)\{(.*?)\}\n", panel).group(1)

    # Inner scroll boxes with overscroll containment swallowed every swipe on phones.
    assert ".receipt-master,.receipt-detail,.receipt-list{max-height:none;overflow:visible;overscroll-behavior:auto}" in phone_rules
    assert ".receipt-layout.showing-detail .receipt-master,.receipt-layout:not(.showing-detail) .receipt-detail{display:none}" in phone_rules
    assert '"btn back-to-list"' in panel and "closeReceipt()" in panel
    assert 'const COMPACT_LAYOUT = "(max-width: 700px)";' in panel
    assert "this._selectedReceipt = isCompactLayout() ? null : this._receiptRows[0] || null;" in panel
    assert "if (receiptKey(row) !== receiptKey(this._selectedReceipt)) return;" in panel


def test_receipt_table_aligns_only_its_own_columns() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    # Descendant selectors also hit the article number inside the first column.
    assert ".receipt-line-detail span:last-child" not in panel
    assert ".receipt-line-detail>:last-child" in panel
    assert ".receipt-grand>:nth-child(2)" in panel


def test_photos_get_a_dimmed_plate_in_dark_themes_and_hover_needs_a_pointer() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    cards = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")

    for source in (panel, cards):
        assert re.search(r'toggleAttribute\("dark-theme",\s*Boolean\((?:value|h)\?\.themes\?\.darkMode\)\)', source)
        assert "mix-blend-mode:multiply" in source
        assert "@media(hover:hover)" in source
    assert ":host([dark-theme]) .product-media{" in panel
    assert ":host([dark-theme]) .deal-image-shell {" in cards
    assert not re.search(r"^\s*\.product:hover", panel, re.MULTILINE)
