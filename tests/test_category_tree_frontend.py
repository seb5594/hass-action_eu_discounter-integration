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
    this.shadowRoot = new TestNode("shadow");
  }
  attachShadow() { return this.shadowRoot; }
}

class TestNode {
  constructor(tagName) {
    this.tagName = tagName;
    this.children = [];
    this.attributes = {};
    this.style = {};
    this.listeners = {};
    this.scrollTop = 0;
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  querySelector(selector) {
    const className = selector.slice(1);
    for (const child of this.children) {
      if (child.className === className) return child;
      const nested = child.querySelector(selector);
      if (nested) return nested;
    }
    return null;
  }
}

const registry = new Map();
const customElements = {
  get: (name) => registry.get(name),
  define: (name, element) => registry.set(name, element),
};
const document = { createElement: (tagName) => new TestNode(tagName) };
const context = vm.createContext({ HTMLElement: TestElement, customElements, document });
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"), context);

const Element = registry.get("ha-selector-action-category-tree-2026-12-16-5");
const tree = new Element();
tree.isConnected = true;
tree.selector = {
  "action-category-tree-2026-12-16-5": {
    options: [
      { value: "wohnen", label: "Wohnen" },
      { value: "wohnen/bettwasche", label: "Bettwäsche", parent: "wohnen" },
    ],
  },
};

assert.equal(tree._selector.options.length, 2);
assert.equal(tree._tree().length, 1);
assert.equal(tree._tree()[0].children.length, 1);

const firstList = tree.shadowRoot.querySelector(".list");
firstList.scrollTop = 72;
firstList.listeners.scroll();
tree.shadowRoot.querySelector(".row").children[0].listeners.click();
assert.equal(tree._expanded.has("wohnen"), true);
tree.value = ["wohnen"];
assert.equal(tree.shadowRoot.querySelector(".list").scrollTop, 72);

const recreated = new Element();
recreated.isConnected = true;
recreated.selector = {
  "action-category-tree-2026-12-16-5": {
    options: [
      { value: "wohnen", label: "Wohnen" },
      { value: "wohnen/bettwasche", label: "Bettwäsche", parent: "wohnen" },
    ],
  },
};
assert.equal(recreated.shadowRoot.querySelector(".list").scrollTop, 72);
assert.equal(recreated._expanded.has("wohnen"), true);

const LegacyElement = registry.get("ha-selector-action-category-tree-2026-12-16-4");
const legacy = new LegacyElement();
legacy.isConnected = true;
legacy.selector = {
  "action-category-tree-2026-12-16-4": {
    options: [{ value: "wohnen", label: "Wohnen" }],
  },
};
assert.equal(legacy._selectorType, "action-category-tree-2026-12-16-4");
assert.equal(legacy._selector.options.length, 1);
"""
    subprocess.run(
        ["node", "-e", script, str(FRONTEND_FILE)],
        check=True,
        capture_output=True,
        text=True,
    )
