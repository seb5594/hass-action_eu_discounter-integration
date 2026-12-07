"""Guard the panel overlay and responsive filter layout against regressions."""

from __future__ import annotations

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

    assert 'src="/action_eu_discounter/brand/icon.png?v=2026.12.07.10"' in panel
    assert '<button class="btn danger" data-clear-receipts type="button">' in panel
    assert 'this.shadowRoot.querySelector("[data-clear-receipts]")?.addEventListener' in panel
    assert (FRONTEND.parent / "brand" / "icon.png").is_file()
    assert '"/action_eu_discounter/brand/icon.png"' in setup.read_text(encoding="utf-8")


def test_frontend_module_urls_are_versioned_to_bypass_home_assistant_cache() -> None:
    from custom_components.action_eu_discounter.sidebar_panel import PANEL_MODULE_URL
    from custom_components.action_eu_discounter.version import INTEGRATION_VERSION

    setup = (FRONTEND.parent / "__init__.py").read_text(encoding="utf-8")
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")

    assert PANEL_MODULE_URL.endswith(f"?v={INTEGRATION_VERSION}")
    assert 'cards_url = f"/action_eu_discounter/cards.js?v={INTEGRATION_VERSION}"' in setup
    assert f"cards.js?v={INTEGRATION_VERSION}" in panel


def test_weekly_deal_service_logs_actionable_tracebacks_and_card_logs_request_context() -> None:
    from custom_components.action_eu_discounter import services

    source = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")
    assert 'console.error("[Action.com card] Home Assistant service request failed"' in source
    assert '"Weekly offers request failed for Action.com entry %s"' in (
        Path(services.__file__).read_text(encoding="utf-8")
    )
