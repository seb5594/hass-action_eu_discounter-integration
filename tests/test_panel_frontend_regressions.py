"""Guard the panel overlay and responsive filter layout against regressions."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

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

    assert 'src="/action_eu_discounter/brand/icon.png?v=2026.12.07.17"' in panel
    assert 'class="btn danger" data-clear-receipts type="button"' in panel
    assert 'this.shadowRoot.querySelector("[data-clear-receipts]")?.addEventListener("click", () => this.openClearReceiptConfirm())' in panel
    assert 'dialog.setAttribute("role", "alertdialog")' in panel
    assert 'if (!window.confirm(this.t.clearReceiptsConfirm))' not in panel
    assert '[Action.com panel] failed to clear local receipt archives' in panel
    assert (FRONTEND.parent / "brand" / "icon.png").is_file()
    assert '"/action_eu_discounter/brand/icon.png"' in setup.read_text(encoding="utf-8")


def test_frontend_module_urls_are_versioned_to_bypass_home_assistant_cache() -> None:
    setup = (FRONTEND.parent / "__init__.py").read_text(encoding="utf-8")
    panel = (FRONTEND / "action-panel.js").read_text(encoding="utf-8")
    sidebar = (FRONTEND.parent / "sidebar_panel.py").read_text(encoding="utf-8")
    version = (FRONTEND.parent / "version.py").read_text(encoding="utf-8")

    assert "?v={INTEGRATION_VERSION}" in sidebar
    assert 'cards_url = f"/action_eu_discounter/cards.js?v={INTEGRATION_VERSION}"' in setup
    assert 'import "/action_eu_discounter/cards.js?v=2026.12.07.17";' in panel
    assert "INTEGRATION_VERSION = \"2026.12.07.17\"" in version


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

    assert 'const PANEL_ELEMENT = "action-com-panel-2026-12-07-17"' in panel
    assert 'PANEL_NAME = f"action-com-panel-{INTEGRATION_VERSION.replace' in sidebar
    assert "Registering Action.com sidebar panel: element=%s module=%s" in sidebar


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


def test_weekly_deal_service_logs_actionable_tracebacks_and_card_logs_request_context() -> None:
    source = (FRONTEND / "action-cards.js").read_text(encoding="utf-8")
    services = (FRONTEND.parent / "services.py").read_text(encoding="utf-8")
    assert 'console.error("[Action.com card] Home Assistant service request failed"' in source
    assert '"Weekly offers request failed for Action.com entry %s"' in (
        services
    )


def test_panel_api_sends_get_params_in_url_and_keeps_post_json() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the frontend transport test")

    result = subprocess.run(
        [
            node,
            "-e",
            r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const registry = new Map();
const requests = [];
const origin = "https://home-assistant.test";
const path = "/api/action_eu_discounter/panel";
const source = fs.readFileSync(process.argv[1], "utf8")
  .replace(/^import "[^"]+";\r?\n/, "");
vm.runInNewContext(source, {
  HTMLElement: class {},
  customElements: {
    get: name => registry.get(name),
    define: (name, value) => registry.set(name, value),
  },
  URLSearchParams,
  window: {
    fetch: async (url, init) => {
      requests.push(new Request(origin + url, init));
      return new Response("{}");
    },
  },
  console,
});
const { api } = registry.get("action-com-panel").prototype;
const nativeHass = {
  async callApi(method, url, ...parameters) {
    if (method === "GET") assert.equal(parameters.length, 0);
    const init = { method };
    if (parameters.length) init.body = JSON.stringify(parameters[0]);
    requests.push(new Request(origin + "/api/" + url, init));
  },
};
const getActions = [
  { action: "bootstrap" },
  { action: "receipts" },
  { action: "receipt", entry_id: "one", receipt_id: "Test/ä +&=?", include_qr: false },
  { action: "search_status", job_id: "a+b" },
];
(async () => {
  for (const hass of [nativeHass, {}]) {
    const panel = { _hass: hass };
    for (const args of getActions) {
      await api.call(panel, "GET", args);
      const request = requests.pop();
      const url = new URL(request.url);
      assert.equal(url.pathname, path);
      assert.equal(request.body, null);
      assert.deepEqual(
        Object.fromEntries(url.searchParams),
        Object.fromEntries(Object.entries(args).map(([key, value]) => [key, String(value)])),
      );
    }
    await api.call(panel, "GET");
    assert.equal(new URL(requests.pop().url).search, "");

    const payload = { action: "refresh", receipts: true };
    await api.call(panel, "POST", payload);
    const request = requests.pop();
    assert.equal(request.method, "POST");
    assert.equal(request.url, origin + path);
    assert.deepEqual(await request.json(), payload);
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
""",
            str(FRONTEND / "action-panel.js"),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
