"""Frontend contract tests for the custom Home Assistant category selector."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND_FILE = (
    Path(__file__).parents[1]
    / "custom_components"
    / "action_eu_discounter"
    / "frontend"
    / "category-tree.js"
)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for frontend tests")
def test_category_tree_unwraps_home_assistant_selector_map():
    script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class TestElement {
  constructor() {
    this.isConnected = false;
    this.shadowRoot = {};
  }
  attachShadow() { return this.shadowRoot; }
}

const registry = new Map();
const customElements = {
  get: (name) => registry.get(name),
  define: (name, element) => registry.set(name, element),
};
const context = vm.createContext({ HTMLElement: TestElement, customElements });
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);

const Element = registry.get("ha-selector-action-category-tree-2026-12-16-2");
const tree = new Element();
tree.selector = {
  "action-category-tree-2026-12-16-2": {
    options: [
      { value: "wohnen", label: "Wohnen" },
      { value: "wohnen/bettwasche", label: "Bettwäsche", parent: "wohnen" },
    ],
  },
};

assert.equal(tree._selector.options.length, 2);
assert.equal(tree._tree().length, 1);
assert.equal(tree._tree()[0].children.length, 1);
"""
    subprocess.run(
        ["node", "-e", script, str(FRONTEND_FILE)],
        check=True,
        capture_output=True,
        text=True,
    )
