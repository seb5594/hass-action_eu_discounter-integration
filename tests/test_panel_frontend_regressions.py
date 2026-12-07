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

    assert (
        ".deal-controls {display:grid;gap:12px;padding:14px;border:1px solid "
        "var(--divider-color);container-type:inline-size" in cards
    )
    assert (
        "@container(max-width:620px){.deal-filters{grid-template-columns:repeat(2,minmax(0,1fr))}"
        ".deal-filters input{grid-column:1/-1}}" in cards
    )


def test_archive_clear_and_brand_icon_are_available_even_when_bootstrap_fails() -> None:
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    setup = FRONTEND.parent / "__init__.py"

    assert 'src="/action_eu_discounter/brand/icon.png"' in panel
    assert '<button class="btn danger" data-clear-receipts type="button">' in panel
    assert 'this.shadowRoot.querySelector("[data-clear-receipts]")?.addEventListener' in panel
    assert (FRONTEND.parent / "brand" / "icon.png").is_file()
    assert '"/action_eu_discounter/brand/icon.png"' in setup.read_text(encoding="utf-8")
