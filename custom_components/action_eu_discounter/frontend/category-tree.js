/* Expandable, bounded checkbox tree used by the product-alert config flow. */
// Keep the selector contract stable across integration releases.
const CURRENT_SELECTOR_TYPE = "action-category-tree-v2";
const SELECTOR_TYPES = [
  CURRENT_SELECTOR_TYPE,
  "action-category-tree-2026-12-16-5",
  "action-category-tree-2026-12-16-4",
  "action-category-tree-2026-12-16-3",
  "action-category-tree-2026-12-16-2",
  "action-category-tree",
];
const treeUiState = new WeakMap();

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
    this._rows = [];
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
    if (!Array.isArray(config?.options)) return;
    if (config === this._selector) return;
    const key = JSON.stringify(config.options);
    if (key === this._optionsKey) {
      treeUiState.set(config, this._state);
      return;
    }
    this._selector = config;
    this._optionsKey = key;
    this._state = treeUiState.get(config) || { top: 0, expanded: new Set() };
    treeUiState.set(config, this._state);
    this._expanded = this._state.expanded;
    this._render();
  }

  get selector() {
    return this._selector;
  }

  set value(value) {
    const next = Array.isArray(value) ? [...new Set(value)] : [];
    if (next.length === this._value.length && next.every((v, i) => v === this._value[i])) return;
    this._value = next;
    this._sync();

  }

  get value() {
    return [...this._value];
  }

  set disabled(value) {
    if (this._disabled === Boolean(value)) return;
    this._disabled = Boolean(value);
    this._sync();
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

  _sync() {
    const selected = new Set(this._value);
    for (const { branch, checkbox, count, disclosure } of this._rows) {
      const matches = branch.slice(1).filter(id => selected.has(id)).length;
      checkbox.checked = selected.has(branch[0]) || matches > 0;
      checkbox.disabled = Boolean(this._disabled);
      if (disclosure) {
        disclosure.disabled = checkbox.disabled;
        count.textContent = matches ? `${matches}/${branch.length - 1}` : "";
      }
    }
  }

  _render() {
    if (!this.isConnected || !this._state) return;
    this._rows = [];
    const state = this._state;
    const style = document.createElement("style");
    style.textContent = `
      :host { display:block; min-width:0; color:var(--primary-text-color); }
      * { box-sizing:border-box; }
      .frame { border:1px solid var(--divider-color); border-radius:12px; overflow:hidden;
        background:var(--card-background-color, var(--secondary-background-color)); }
      .list { max-height:min(42vh, 360px); min-height:76px; overflow:auto;
        -webkit-overflow-scrolling:touch; touch-action:pan-y pinch-zoom; scrollbar-gutter:stable; padding:3px 4px; }
      .row { display:flex; align-items:center; min-height:34px; gap:2px; padding:0 6px;
        border-radius:8px; }
      .row:hover { background:var(--secondary-background-color); }
      .disclosure { width:32px; height:32px; padding:0; flex:0 0 32px; border:0; border-radius:50%;
        background:transparent; color:var(--secondary-text-color); font:inherit; font-size:1.15rem;
        cursor:pointer; }
      .disclosure:hover { background:var(--divider-color); color:var(--primary-text-color); }
      .spacer { width:32px; flex:0 0 32px; }
      input { accent-color:var(--primary-color); width:18px; height:18px; flex:0 0 18px; margin:0 3px 0 0;
        cursor:pointer; }
      label { display:flex; align-items:center; gap:9px; flex:1; min-width:0; min-height:34px;
        font-size:.95rem; line-height:1.25; cursor:pointer; }
      .name { overflow-wrap:anywhere; }
      .empty { margin:0; padding:16px 12px; color:var(--secondary-text-color); font-size:.9rem; }
      .count { margin-left:auto; color:var(--secondary-text-color); font-size:.78rem; white-space:nowrap; }
      :host([disabled]) { opacity:.55; pointer-events:none; }
      @supports (height:100dvh) { .list { max-height:min(42dvh, 22.5rem); } }
      @media (max-width:600px) {
        .list { max-height:min(38vh, 300px); }
        .row { min-height:38px; } .disclosure { width:38px; height:38px; flex-basis:38px; } label { min-height:38px; }
        @supports (height:100dvh) { .list { max-height:min(42svh, 18rem); } }
      }
    `;
    const frame = document.createElement("div");
    frame.className = "frame";
    const list = document.createElement("div");
    list.className = "list";
    list.setAttribute("role", "tree");
    list.setAttribute("aria-label", this._selector?.label || "Kategorien");
    list.addEventListener("scroll", () => {
      state.top = Math.max(0, list.scrollTop);
    }, { passive: true });
    const isGerman = (this._hass?.language || "").toLowerCase().startsWith("de");
    const appendNode = (node, depth, container, ancestors = []) => {
      const branch = this._descendants(node);
      const expanded = this._expanded.has(node.value);
      let disclosure, group, count;
      const row = document.createElement("div");
      row.className = "row";
      row.setAttribute("role", "treeitem");
      row.setAttribute("aria-level", String(depth + 1));
      row.style.paddingInlineStart = `${depth * 15}px`;
      if (node.children.length) row.setAttribute("aria-expanded", String(expanded));

      if (node.children.length) {
        group = document.createElement("div");
        group.setAttribute("role", "group");
        disclosure = document.createElement("button");
        disclosure.type = "button";
        disclosure.className = "disclosure";
        const show = (open) => {
          group.hidden = !open;
          disclosure.textContent = open ? "−" : "+";
          const action = open ? (isGerman ? "Einklappen" : "Collapse")
            : (isGerman ? "Ausklappen" : "Expand");
          disclosure.setAttribute("aria-label", `${action} ${node.label}`);
          disclosure.setAttribute("aria-expanded", String(open));
          row.setAttribute("aria-expanded", String(open));
        };
        show(expanded);
        disclosure.addEventListener("click", () => {
          if (group.hidden) this._expanded.add(node.value);
          else this._expanded.delete(node.value);
          show(group.hidden);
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

      checkbox.disabled = Boolean(this._disabled);
      checkbox.setAttribute("aria-label", node.label);
      checkbox.addEventListener("change", () => {
        const next = new Set(this._value);


        if (checkbox.checked) branch.forEach((slug) => next.add(slug));
        else {
          branch.forEach((slug) => next.delete(slug));
          // A retained parent slug would still match a deselected child.
          for (const id of ancestors) next.delete(id);
        }
        this._value = [...next].sort();
        this._sync();
        this.dispatchEvent(new CustomEvent("value-changed", {
          detail: { value: [...this._value] }, bubbles: true, composed: true,
        }));
      });
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = node.label;
      label.append(checkbox, name);
      if (group) {
        count = document.createElement("span");
        count.className = "count";
        label.append(count);
      }
      this._rows.push({ branch, checkbox, count, disclosure });
      row.append(label);
      container.append(row);
      if (group) {
        container.append(group);
        const path = [...ancestors, node.value];
        node.children.forEach(child => appendNode(child, depth + 1, group, path));
      }
    };
    if (this._selector.options.length) {
      this._tree().forEach(root => appendNode(root, 0, list));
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
    this._sync();
    list.scrollTop = state.top;
  }
}

for (const selectorType of SELECTOR_TYPES) {
  const elementType = `ha-selector-${selectorType}`;
  if (!customElements.get(elementType)) {
    customElements.define(elementType, class extends HASelectorActionCategoryTree {});
  }
}
