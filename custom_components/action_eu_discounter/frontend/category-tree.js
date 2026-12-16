/* Expandable, bounded checkbox tree used by the product-alert config flow. */
// Match the versioned selector type from category_selector.py. This also avoids
// Home Assistant retaining an older custom element with the same tag name.
const CURRENT_SELECTOR_TYPE = "action-category-tree-2026-12-16-5";
const SELECTOR_TYPES = [
  CURRENT_SELECTOR_TYPE,
  "action-category-tree-2026-12-16-4",
  "action-category-tree-2026-12-16-3",
  "action-category-tree-2026-12-16-2",
  "action-category-tree",
];
const treeUiState = new Map();

class HASelectorActionCategoryTree extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._selector = { options: [] };
    this._value = [];
    this._expanded = new Set();
    this._optionsKey = "";
    this._scrollTop = 0;
    this._selectorType = CURRENT_SELECTOR_TYPE;
    this._scrollKey = CURRENT_SELECTOR_TYPE;
  }

  set hass(value) {
    this._hass = value;
  }

  get hass() {
    return this._hass;
  }

  set selector(value) {
    // ha-selector passes the serialized selector map, e.g.
    // Accept the current and recent selector names so mixed HA reload states
    // cannot make the control disappear during an integration update.
    const selectorMap = value?.selector && typeof value.selector === "object"
      ? value.selector
      : value;
    const providedType = SELECTOR_TYPES.find((type) => selectorMap?.[type] != null);
    this._selectorType = providedType || CURRENT_SELECTOR_TYPE;
    const config = providedType ? selectorMap[providedType] : selectorMap;
    this._selector = config && typeof config === "object" ? config : { options: [] };
    const key = JSON.stringify(this._selector.options || []);
    if (key !== this._optionsKey) {
      this._optionsKey = key;
      this._expanded.clear();
    }
    this._scrollKey = `${this._selectorType}:${key}`;
    const savedState = treeUiState.get(this._scrollKey);
    this._scrollTop = savedState?.scrollTop || 0;
    this._expanded = new Set(savedState?.expanded || []);
    this._render();
  }

  get selector() {
    return this._selector;
  }

  set value(value) {
    this._value = Array.isArray(value) ? [...new Set(value)] : [];
    this._render();
  }

  get value() {
    return [...this._value];
  }

  set disabled(value) {
    this._disabled = Boolean(value);
    this._render();
  }

  connectedCallback() {
    this._render();
  }

  _tree() {
    const byId = new Map();
    for (const option of this._selector?.options || []) {
      if (option?.value) byId.set(option.value, { ...option, children: [] });
    }
    const roots = [];
    for (const node of byId.values()) {
      const pathParent = node.value.includes("/")
        ? node.value.slice(0, node.value.lastIndexOf("/"))
        : "";
      const parent = byId.get(node.parent || pathParent);
      if (parent && parent !== node) parent.children.push(node);
      else roots.push(node);
    }
    const sort = (nodes) => {
      nodes.sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: "base" }));
      nodes.forEach((node) => sort(node.children));
    };
    sort(roots);
    return roots;
  }

  _descendants(node) {
    const result = [node.value];
    for (const child of node.children) result.push(...this._descendants(child));
    return result;
  }

  _rememberUiState(scrollTop = this._scrollTop) {
    this._scrollTop = Math.max(0, Number(scrollTop) || 0);
    treeUiState.set(this._scrollKey, {
      scrollTop: this._scrollTop,
      expanded: [...this._expanded],
    });
  }

  _render() {
    if (!this.shadowRoot || !this.isConnected) return;
    const previousList = this.shadowRoot.querySelector(".list");
    if (previousList) this._rememberUiState(previousList.scrollTop);
    const style = document.createElement("style");
    style.textContent = `
      :host { display:block; min-width:0; color:var(--primary-text-color); }
      * { box-sizing:border-box; }
      .frame { border:1px solid var(--divider-color); border-radius:12px; overflow:hidden;
        background:var(--card-background-color, var(--secondary-background-color)); }
      .list { max-height:min(42vh, 360px); min-height:76px; overflow:auto;
        -webkit-overflow-scrolling:touch; touch-action:pan-y; scrollbar-gutter:stable; padding:4px 8px; }
      .row { display:flex; align-items:center; min-height:42px; gap:7px; padding:3px 7px;
        border-radius:8px; }
      .row:hover { background:var(--secondary-background-color); }
      .disclosure { width:32px; height:32px; padding:0; flex:0 0 32px; border:0; border-radius:50%;
        background:transparent; color:var(--secondary-text-color); font:inherit; font-size:1.15rem;
        cursor:pointer; }
      .disclosure:hover { background:var(--divider-color); color:var(--primary-text-color); }
      .spacer { width:32px; flex:0 0 32px; }
      input { accent-color:var(--primary-color); width:18px; height:18px; flex:0 0 18px; margin:0 3px 0 0;
        cursor:pointer; }
      label { display:flex; align-items:center; gap:9px; flex:1; min-width:0; min-height:36px;
        font-size:.95rem; line-height:1.25; cursor:pointer; }
      .name { overflow-wrap:anywhere; }
      .empty { margin:0; padding:16px 12px; color:var(--secondary-text-color); font-size:.9rem; }
      .count { margin-left:auto; color:var(--secondary-text-color); font-size:.78rem; white-space:nowrap; }
      :host([disabled]) { opacity:.55; pointer-events:none; }
      @supports (height:100dvh) { .list { max-height:min(42dvh, 22.5rem); } }
      @media (max-width:600px) {
        .list { max-height:min(38vh, 300px); }
        .row { min-height:44px; }
        @supports (height:100dvh) { .list { max-height:min(40dvh, 18rem); } }
      }
    `;
    const frame = document.createElement("div");
    frame.className = "frame";
    const list = document.createElement("div");
    list.className = "list";
    list.setAttribute("role", "tree");
    list.setAttribute("aria-label", this._selector?.label || "Kategorien");
    list.addEventListener("scroll", () => {
      this._rememberUiState(list.scrollTop);
    }, { passive: true });
    const isGerman = (this._hass?.language || "").toLowerCase().startsWith("de");
    const selected = new Set(this._value);
    const options = Array.isArray(this._selector?.options) ? this._selector.options : [];
    const appendNode = (node, depth) => {
      const descendants = this._descendants(node);
      const selectedCount = descendants.filter((slug) => selected.has(slug)).length;
      const selectedChildren = descendants.slice(1).filter((slug) => selected.has(slug)).length;
      const isSelected = selectedCount > 0;
      const expanded = this._expanded.has(node.value);
      const row = document.createElement("div");
      row.className = "row";
      row.setAttribute("role", "treeitem");
      row.setAttribute("aria-level", String(depth + 1));
      row.style.paddingInlineStart = `${7 + depth * 20}px`;
      if (node.children.length) row.setAttribute("aria-expanded", String(expanded));

      if (node.children.length) {
        const disclosure = document.createElement("button");
        disclosure.type = "button";
        disclosure.className = "disclosure";
        disclosure.textContent = expanded ? "−" : "+";
        const expandLabel = expanded
          ? (isGerman ? "Einklappen" : "Collapse")
          : (isGerman ? "Ausklappen" : "Expand");
        disclosure.setAttribute("aria-label", `${expandLabel}: ${node.label}`);
        disclosure.setAttribute("aria-expanded", String(expanded));
        disclosure.addEventListener("click", () => {
          if (this._expanded.has(node.value)) this._expanded.delete(node.value);
          else this._expanded.add(node.value);
          this._render();
        });
        row.append(disclosure);
      } else {
        const spacer = document.createElement("span");
        spacer.className = "spacer";
        row.append(spacer);
      }

      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = isSelected;
      checkbox.disabled = Boolean(this._disabled);
      checkbox.setAttribute("aria-label", node.label);
      checkbox.addEventListener("change", () => {
        const next = new Set(this._value);
        const branch = this._descendants(node);
        // A selected parent controls its complete branch. Checking a partially
        // selected parent completes it; unchecking a fully selected one clears it.
        if (checkbox.checked) branch.forEach((slug) => next.add(slug));
        else branch.forEach((slug) => next.delete(slug));
        this._value = [...next].sort();
        this._render();
        this.dispatchEvent(new CustomEvent("value-changed", {
          detail: { value: [...this._value] }, bubbles: true, composed: true,
        }));
      });
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = node.label;
      label.append(checkbox, name);
      if (node.children.length && selectedChildren > 0 && selectedChildren < descendants.length - 1) {
        const count = document.createElement("span");
        count.className = "count";
        count.textContent = `${selectedChildren}/${descendants.length - 1}`;
        label.append(count);
      }
      row.append(label);
      list.append(row);
      if (expanded) node.children.forEach((child) => appendNode(child, depth + 1));
    };
    if (options.length) {
      this._tree().forEach((root) => appendNode(root, 0));
    } else {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.setAttribute("role", "status");
      empty.textContent = isGerman
        ? "Kategorien sind derzeit nicht verfügbar. Öffne den Dialog erneut, um es noch einmal zu versuchen."
        : "Categories are unavailable. Reopen this dialog to try again.";
      list.append(empty);
    }
    frame.append(list);
    this.shadowRoot.replaceChildren(style, frame);
    list.scrollTop = this._scrollTop;
    this._rememberUiState(list.scrollTop);
  }
}

for (const selectorType of SELECTOR_TYPES) {
  const elementType = `ha-selector-${selectorType}`;
  if (!customElements.get(elementType)) {
    customElements.define(elementType, HASelectorActionCategoryTree);
  }
}
