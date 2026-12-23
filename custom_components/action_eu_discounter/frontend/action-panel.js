import "/action_eu_discounter/cards.js?v=2026.12.23.1";

// Home Assistant's hass.callApi prepends /api/ itself.
const API = "action_eu_discounter/panel";
const copy = {
  de: {
    title: "Action.com", new: "Neuheiten", deals: "Angebote", receipts: "Kassenbons",
    pendingEntries: "Action.com-Konfiguration wird geladen. Aktualisiere gleich noch einmal.",
    noEntries: "Keine aktive Action.com-Konfiguration geladen. Prüfe Geräte & Dienste → Action.com.",
    all: "Alles", current: "Aktuelle Woche", next: "Nächste Woche", search: "Suchen",
    searchProducts: "Produkte suchen", searchReceipts: "Artikelnummer, Bezeichnung oder Preis suchen",
    refresh: "Aktualisieren", sort: "Sortieren", priceUp: "Preis aufsteigend",
    priceDown: "Preis absteigend", name: "Name A–Z", category: "Kategorie", discount: "Größte Ersparnis",
    regularPrice: "Regulärer Preis", valid: "gültig", updated: "Stand",
    shop: "Ländershop verbunden", shops: "Ländershops verbunden",
    noProducts: "Keine passenden Produkte gefunden.", noReceipts: "Keine Kassenbons gefunden.",
    loading: "Wird geladen …", error: "Fehler", profile: "Produktalarm",
    manage: "Produktalarme verwalten", add: "Hinzufügen", edit: "Bearbeiten", remove: "Entfernen",
    save: "Speichern", cancel: "Abbrechen", nickname: "Anzeigename", person: "Home-Assistant-Person",
    choosePerson: "Keine Person", keywords: "Suchbegriffe", keywordsHint: "Begriff eingeben und Enter drücken",
    watch: "Beobachten", autoNotify: "Bei neuen Treffern benachrichtigen",
    enabled: "Produktalarm aktiv", showInPanel: "Treffer im Panel anzeigen (auch bei pausierten Benachrichtigungen)", paused: "pausiert",
    newWatch: "Neuheiten", dealWatch: "Wochenangebote", scope: "Angebotszeitraum",
    bothWeeks: "Aktuelle und nächste Woche", currentOnly: "Nur aktuelle Woche",
    categories: "Kategorien", allCategories: "Alle Kategorien", selectCategory: "Kategorie auswählen",
    emptyProfiles: "Noch keine Produktalarme. Lege einen Alarm an, um passende Treffer hier zu sehen.",
    profileSaved: "Produktalarm gespeichert.", profileRemoved: "Produktalarm entfernt.",
    selectEntry: "Ländershop", actionHelp: "Benachrichtigungsaktionen kannst du weiter unter Einstellungen → Geräte & Dienste → Action.com → Optionen bearbeiten.",
    date: "Datum", time: "Uhrzeit", quantity: "Menge", price: "Preis", total: "Gesamt",
    receiptNo: "Kassenbon-Nr.", payment: "Zahlungsart", customerCard: "Kundenkarte", vat: "MwSt.",
    included: "Inkl.", excluded: "Exkl.", noSelection: "Wähle links einen Kassenbon aus.",
    original: "Original Bon", openOriginal: "Originalbon ansehen", app: "Action App", allReceipts: "Alle Kassenbons",
    qr: "QR-Code", noQr: "Für diesen Bon wurde kein QR-Code geliefert.",
    progress: "Bons durchsucht", matches: "Treffer", scanning: "Treffer erscheinen während der Suche.",
    failed: "Einige Bons konnten nicht geladen werden. Die übrigen Treffer bleiben sichtbar.",
    archive: "Lokal archiviert", returnUntil: "Rückgabe bis", warranty: "Garantie",
    clearReceipts: "Bon-Datenbank leeren",
    clearReceiptsConfirm: "Alle lokal gespeicherten Kassenbons dieser Integration endgültig löschen? Die Bons in deinem Action.com-Konto bleiben erhalten.",
    clearReceiptsCancel: "Abbrechen", clearReceiptsAction: "Jetzt löschen", clearingReceipts: "Bon-Datenbank wird geleert …",
    receiptsCleared: "Lokale Bon-Datenbank wurde geleert.",
    street: "Filiale", untitled: "Produktalarm", removeConfirm: "Diesen Produktalarm entfernen?",
    article: "Artikel", allOffers: "Alle Angebote", emptyReceipts: "Für dieses Konto sind keine Bons verfügbar.",
  },
  en: {
    title: "Action.com", new: "New arrivals", deals: "Offers", receipts: "Receipts",
    pendingEntries: "Loading the Action.com configuration. Refresh again in a moment.",
    noEntries: "No active Action.com configuration is loaded. Check Settings → Devices & services → Action.com.",
    all: "All", current: "Current week", next: "Next week", search: "Search",
    searchProducts: "Search products", searchReceipts: "Search item number, name, or price",
    refresh: "Refresh", sort: "Sort", priceUp: "Price low to high",
    priceDown: "Price high to low", name: "Name A–Z", category: "Category", discount: "Biggest saving",
    regularPrice: "Regular price", valid: "valid", updated: "Updated",
    shop: "storefront connected", shops: "storefronts connected",
    noProducts: "No matching products found.", noReceipts: "No receipts found.",
    loading: "Loading …", error: "Error", profile: "Product alert",
    manage: "Manage product alerts", add: "Add", edit: "Edit", remove: "Remove",
    save: "Save", cancel: "Cancel", nickname: "Display name", person: "Home Assistant person",
    choosePerson: "No person", keywords: "Search terms", keywordsHint: "Enter a term and press Enter",
    watch: "Watch", autoNotify: "Notify when new matches appear",
    enabled: "Product alert enabled", showInPanel: "Show matches in panel (even when notifications are paused)", paused: "paused",
    newWatch: "New arrivals", dealWatch: "Weekly offers", scope: "Offer period",
    bothWeeks: "Current and next week", currentOnly: "Current week only",
    categories: "Categories", allCategories: "All categories", selectCategory: "Select a category",
    emptyProfiles: "No product alerts yet. Add one to see matching products here.",
    profileSaved: "Product alert saved.", profileRemoved: "Product alert removed.",
    selectEntry: "Storefront", actionHelp: "You can still edit notification actions under Settings → Devices & services → Action.com → Options.",
    date: "Date", time: "Time", quantity: "Qty", price: "Price", total: "Total",
    receiptNo: "Receipt no.", payment: "Payment", customerCard: "Customer card", vat: "VAT",
    included: "Incl.", excluded: "Excl.", noSelection: "Choose a receipt from the list.",
    original: "Original receipt", openOriginal: "View original receipt", app: "Action App", allReceipts: "All receipts",
    qr: "QR code", noQr: "No QR code was supplied for this receipt.",
    progress: "Receipts scanned", matches: "Matches", scanning: "Matches appear as the search progresses.",
    failed: "Some receipts could not be loaded. Other matches remain visible.",
    archive: "Saved locally", returnUntil: "Return until", warranty: "Warranty",
    clearReceipts: "Clear receipt database",
    clearReceiptsConfirm: "Permanently delete all Action.com receipts saved locally by this integration? Receipts in your Action.com account will remain.",
    clearReceiptsCancel: "Cancel", clearReceiptsAction: "Delete now", clearingReceipts: "Clearing receipt database …",
    receiptsCleared: "Local receipt database cleared.",
    street: "Store", untitled: "Product alert", removeConfirm: "Remove this product alert?",
    article: "Item", allOffers: "All offers", emptyReceipts: "No receipts are available for this account.",
  },
};

const css = `
  :host{display:block;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,Roboto,"Noto Sans",sans-serif);}
  *{box-sizing:border-box}button,input,select{font:inherit}button{cursor:pointer}
  .app{max-width:1600px;margin:0 auto;padding:clamp(12px,2.4vw,28px);min-height:100%;}
  .top{display:grid;grid-template-columns:44px minmax(0,1fr) auto;align-items:center;gap:14px;margin-bottom:18px;position:relative}
  .top .brand{grid-column:2;justify-self:center}
  .brand{display:flex;align-items:center;gap:12px;min-width:0}.brand-mark{display:grid;place-items:center;width:46px;height:46px;padding:4px;flex:none;border-radius:14px;background:#fff;box-shadow:0 6px 18px #082c8428}.brand-mark img{display:block;width:100%;height:100%;object-fit:contain}
  .menu-toggle{flex:none;min-width:44px;padding-inline:10px;font-size:1.15rem;line-height:1}
  .top-actions{display:flex;align-items:center;justify-content:flex-end;gap:8px;flex-wrap:wrap}
  h1{font-size:clamp(1.3rem,3vw,1.8rem);line-height:1.15;margin:0;font-weight:760;letter-spacing:-.02em}
  .sub{margin-top:4px;color:var(--secondary-text-color);font-size:.88rem}
  .icon-btn,.btn{min-height:42px;padding:9px 14px;border:1px solid var(--divider-color);border-radius:14px;background:var(--card-background-color);color:var(--primary-text-color);font-weight:650;transition:transform .15s ease,background .15s ease,border-color .15s ease}
  .btn.primary{border:0;background:#123d88;color:#fff}.btn.tonal{background:color-mix(in srgb,var(--primary-color) 12%,var(--card-background-color));color:var(--primary-color);border-color:transparent}.btn.danger{color:var(--error-color)}.btn:disabled{opacity:.55;cursor:default;transform:none}
  .tabs{display:flex;gap:7px;overflow:auto;padding:3px 1px 12px;border-bottom:1px solid var(--divider-color);scrollbar-width:thin}
  .tab{flex:none;padding:10px 16px;border:0;border-radius:999px;background:transparent;color:var(--secondary-text-color);font-weight:680;white-space:nowrap}
  .tab.active{background:#123d88;color:#fff;box-shadow:0 4px 14px #123d8824}
  .content{padding-top:16px}.toolbar{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:12px}
  .field{min-height:42px;padding:9px 12px;border:1px solid var(--divider-color);border-radius:13px;background:var(--card-background-color);color:var(--primary-text-color);min-width:0}
  input.field{flex:1 1 240px}.toolbar select.field{flex:0 1 210px}.toolbar .spacer{flex:1}
  .weeks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px;padding:4px;
    background:var(--secondary-background-color);border-radius:16px;margin-bottom:12px}
  .week{display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px;
    font:inherit;font-weight:600;font-size:.9rem;min-height:44px;background:transparent;
    border:0;border-radius:12px;color:var(--primary-text-color);padding:6px;cursor:pointer}
  .week[aria-pressed=true]{background:var(--primary-color);color:var(--text-primary-color,#fff)}
  .week span{font-size:.8rem;background:rgba(127,127,127,.22);padding:2px 6px;border-radius:12px}
  .profile-tabs{display:flex;gap:7px;overflow:auto;margin:0 0 14px;padding:3px 1px 8px;scrollbar-width:thin}
  .profile-tab{flex:none;padding:8px 13px;border:1px solid var(--divider-color);border-radius:999px;background:var(--card-background-color);color:var(--primary-text-color);font-weight:600;white-space:nowrap}
  .profile-tab.active{background:#e8efff;color:#102f79;border-color:#bdd0ff}
  .product-groups{display:grid;gap:18px}.group{display:grid;gap:11px}.group-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;padding:0 2px}.group-head h2{margin:0;font-size:1.12rem}.muted{color:var(--secondary-text-color);font-size:.84rem}
  .products{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(240px,100%),1fr));gap:13px}
  .product{display:flex;flex-direction:column;min-width:0;overflow:hidden;border:1px solid var(--divider-color);border-radius:20px;background:var(--card-background-color);box-shadow:0 2px 8px #00000007;transition:transform .16s ease,box-shadow .16s ease;content-visibility:auto;contain-intrinsic-size:310px}
  .product-media{position:relative;display:flex;align-items:center;justify-content:center;height:166px;padding:12px;background:linear-gradient(145deg,#f3f6fb,#fff)}.product-media img{display:block;width:100%;height:100%;object-fit:contain}.product-media .placeholder{width:52px;height:52px;fill:#b7c3d4}
  .saving{position:absolute;top:10px;left:10px;padding:4px 8px;border-radius:999px;background:#d97913;color:#fff;font-size:.76rem;font-weight:760;font-variant-numeric:tabular-nums}
  .product-main{display:grid;grid-template-columns:minmax(0,1fr);gap:7px;padding:14px;flex:1}.product-title{font-weight:680;line-height:1.35;overflow-wrap:anywhere;hyphens:auto;color:var(--primary-text-color);text-decoration:none}.product-desc{color:var(--secondary-text-color);font-size:.8rem;line-height:1.35;overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
  .product-foot{display:flex;align-items:end;justify-content:space-between;gap:8px;margin-top:auto}.price{display:grid;justify-items:end;gap:1px;text-align:right}.price-regular{color:var(--secondary-text-color);font-size:.8rem;font-variant-numeric:tabular-nums}.price-unit{color:var(--secondary-text-color);font-size:.72rem}.product-price{font-size:1.05rem;font-weight:760;font-variant-numeric:tabular-nums}.product-price.offer{color:#d97913}.product-code{color:var(--secondary-text-color);font-size:.78rem}
  @media(hover:hover){.btn:hover,.icon-btn:hover{transform:translateY(-1px);border-color:var(--primary-color)}.product:hover{transform:translateY(-2px);box-shadow:0 10px 25px #00000012}.product-title:hover{color:var(--primary-color)}.receipt-row:hover{background:var(--secondary-background-color)}}
  /* Dark themes: photos sit on a dimmed, inset plate instead of a bright white band. The
     photos have transparent or white backgrounds ("multiply" blends white into the plate),
     and many products are too dark to stand on the dark card itself. */
  :host([dark-theme]) .product-media{margin:8px 8px 0;border-radius:14px;background:radial-gradient(circle at 50% 38%,#e8ecf1,#cdd4dd);isolation:isolate}
  :host([dark-theme]) .product-media img{mix-blend-mode:multiply}:host([dark-theme]) .product-media .placeholder{fill:#8793a5}
  .empty,.notice{padding:24px;border:1px dashed var(--divider-color);border-radius:18px;color:var(--secondary-text-color);text-align:center;background:var(--card-background-color)}
  .receipt-layout{display:grid;grid-template-columns:minmax(290px,390px) minmax(0,1fr);gap:16px;height:calc(100dvh - 220px);min-height:480px;max-height:1100px}
  .receipt-master,.receipt-detail{min-width:0;min-height:0;border:1px solid var(--divider-color);border-radius:20px;background:var(--card-background-color);overflow:hidden}
  .receipt-master{display:flex;flex-direction:column}.receipt-search{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;padding:12px;border-bottom:1px solid var(--divider-color)}.receipt-search input{width:100%}.receipt-actions{display:flex;justify-content:space-between;gap:8px;padding:8px 12px;border-bottom:1px solid var(--divider-color)}.receipt-actions .danger{color:var(--error-color)}.receipt-list{overflow:auto;overscroll-behavior:contain;padding:9px;scrollbar-width:thin}
  .receipt-row{display:grid;width:100%;gap:5px;margin:0 0 8px;padding:12px 12px;border:1px solid transparent;border-radius:15px;background:transparent;color:inherit;text-align:left;transition:background .16s ease,border-color .16s ease;content-visibility:auto;contain-intrinsic-size:78px}
  .receipt-row.active{border-color:#6792ef;background:color-mix(in srgb,#1d4d93 12%,var(--card-background-color));box-shadow:inset 3px 0 #3673df}
  .receipt-mainline{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:10px}.receipt-date{min-width:0;font-size:.9rem;font-weight:620;font-variant-numeric:tabular-nums;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.receipt-total{font-weight:760;font-variant-numeric:tabular-nums;white-space:nowrap}.receipt-place{min-width:0;color:var(--secondary-text-color);font-size:.8rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.receipt-source{font-size:.7rem;color:#64748b}
  .receipt-detail{overflow:auto;overscroll-behavior:contain;padding:clamp(12px,2vw,24px);animation:receipt-enter .22s ease-out}.receipt-empty{height:100%;display:grid;place-items:center;color:var(--secondary-text-color);text-align:center;padding:24px}
  @keyframes receipt-enter{from{opacity:.45;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
  .detail-toolbar{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:8px;margin-bottom:13px}.detail-toolbar .app-link{justify-self:start}.detail-toolbar h2{margin:0;font-size:1.08rem;text-align:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.detail-toolbar .actions .btn{white-space:nowrap}.detail-toolbar .actions{justify-self:end;display:flex;gap:6px}.back-to-list{display:none}
  .receipt-paper{width:min(100%,760px);margin:0 auto;padding:clamp(18px,3vw,34px);display:grid;gap:15px;background:#fff;color:#161616;border-radius:8px;box-shadow:0 4px 20px #172b4419;font-family:Arial,Helvetica,sans-serif;line-height:1.38}
  .receipt-logo{display:flex;justify-content:center;padding:4px 0 10px}.receipt-logo svg{width:min(34vw,190px);height:auto}.receipt-store{display:grid;gap:4px;text-align:center;padding-bottom:16px}.receipt-store strong{font-size:1.1rem}.receipt-store span{font-size:.88rem;color:#555}
  .receipt-table{display:grid;border-top:1px solid #dedede}.receipt-head,.receipt-line-detail,.receipt-grand{display:grid;grid-template-columns:minmax(0,1fr) 58px minmax(72px,auto);gap:10px;align-items:start}.receipt-head{padding:9px 0;border-bottom:1px solid #ddd;font-weight:700;font-size:.83rem}.receipt-head>:nth-child(2),.receipt-line-detail>:nth-child(2),.receipt-grand>:nth-child(2){text-align:center}.receipt-head>:last-child,.receipt-line-detail>:last-child,.receipt-grand>:last-child{text-align:right;white-space:nowrap}
  .receipt-line-detail{padding:10px 0;border-bottom:1px solid #eee}.receipt-item-copy{display:grid;gap:2px}.receipt-item-code{font-size:.8rem;color:#777}.receipt-price-offer{color:#d97913;font-weight:700}.receipt-grand{padding:12px 0;border-top:1px solid #ccc;font-weight:750}.receipt-meta{display:grid;gap:8px;padding-top:5px}.receipt-meta-row{display:flex;justify-content:space-between;gap:12px}.receipt-meta-row span{color:#555}.receipt-vat{display:grid;grid-template-columns:.7fr 1fr 1fr 1fr;gap:6px 7px;color:#717171;font-size:.75rem}.receipt-vat>*{text-align:right}.receipt-vat>*:nth-child(4n+1){text-align:left}.receipt-note{padding:13px 15px;border:2px solid #61934d;border-radius:12px;color:#477d38;font-size:.86rem}.receipt-qr{display:grid;justify-items:center;gap:9px;padding-top:2px;text-align:center}.receipt-qr img{width:min(58vw,280px);height:auto;padding:10px;border:1px solid #edf0f3;border-radius:18px;background:#fff}.receipt-thanks{text-align:center;font-weight:750;margin:4px 0 0}.receipt-footer{text-align:center;margin:0;font-size:.87rem}.receipt-match{outline:2px solid #4d86dc;outline-offset:3px;border-radius:6px}
  .progress{display:flex;align-items:center;gap:8px;padding:0 12px 11px;color:var(--secondary-text-color);font-size:.82rem}.progress:before{content:"";width:8px;height:8px;border-radius:50%;background:var(--primary-color);animation:pulse 1.1s ease-in-out infinite alternate}@keyframes pulse{to{opacity:.3;transform:scale(.7)}}
  .overlay{position:fixed;inset:0;z-index:1000;display:grid;place-items:center;padding:14px;background:#0b1524a6;backdrop-filter:blur(7px)}.dialog{width:min(760px,100%);max-height:min(92dvh,1000px);overflow:auto;border:1px solid var(--divider-color);border-radius:24px;background:var(--card-background-color);box-shadow:0 24px 70px #0005;padding:clamp(16px,3vw,28px);animation:receipt-enter .18s ease-out}
  .dialog-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:14px}.dialog-head h2{margin:0}.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.form-field{display:grid;gap:6px}.form-field.full{grid-column:1/-1}.form-field label,.group-label{font-size:.82rem;font-weight:680}.form-field input,.form-field select{width:100%;min-height:42px;padding:10px 12px;border:1px solid var(--divider-color);border-radius:12px;background:var(--secondary-background-color);color:var(--primary-text-color)}
  .checks{display:flex;gap:14px;flex-wrap:wrap}.check{display:flex;align-items:center;gap:8px;min-height:42px}.check input{width:18px;height:18px;accent-color:#245eab}.tree{display:grid;gap:4px;max-height:300px;overflow:auto;padding:8px 3px;border:1px solid var(--divider-color);border-radius:14px}.tree-node{min-width:0}.tree-row{display:flex;align-items:center;gap:9px;padding:6px 8px 6px calc(8px + var(--tree-indent,0px));border-radius:9px}.tree-row:hover{background:var(--secondary-background-color)}.tree-row input{width:18px;height:18px;accent-color:#245eab}.tree-expand,.tree-expand-spacer{display:grid;place-items:center;width:24px;height:24px;flex:none;padding:0;border:1px solid var(--divider-color);border-radius:7px;background:var(--card-background-color);color:var(--primary-text-color);font-weight:750}.tree-expand-spacer{border-color:transparent;background:transparent}.chips{display:flex;gap:6px;flex-wrap:wrap}.chip{padding:5px 9px;border-radius:999px;background:#e8efff;color:#164287;font-size:.82rem}.keywords-input{display:flex;gap:7px}.keywords-input input{flex:1;min-width:0}.dialog-foot{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:18px;flex-wrap:wrap}.toast{position:fixed;bottom:20px;left:50%;z-index:2000;transform:translateX(-50%);padding:11px 16px;border-radius:999px;background:#172b44;color:#fff;box-shadow:0 6px 24px #0003}
  action-receipts-card.modal-host{position:fixed;inset:0;width:100vw;height:100dvh;z-index:1300;pointer-events:none}
  action-receipts-card.modal-host.modal-open,action-receipts-card.modal-host.modal-open *{pointer-events:auto}
  @media(max-width:900px){.receipt-layout{grid-template-columns:minmax(250px,340px) minmax(0,1fr)}}
  @media(max-width:700px){.app{padding:12px}.top{margin-bottom:10px;grid-template-columns:40px minmax(0,1fr) 40px;gap:7px}.top .brand{gap:7px}.brand-mark{width:40px;height:40px;border-radius:12px}.brand h1{font-size:1.08rem}.brand .sub{font-size:.72rem}.top-actions{width:auto;gap:4px}.top-actions .icon-btn{min-width:40px;padding:7px}.toolbar input.field{flex:1 1 100%;width:100%}.toolbar select.field{flex:1 1 calc(50% - 6px);width:calc(50% - 6px);max-width:none}.toolbar .spacer{display:none}.toolbar>.btn{flex:1 1 calc(50% - 6px)}.receipt-layout{display:block;height:auto;max-height:none;min-height:0}.receipt-layout.showing-detail .receipt-master,.receipt-layout:not(.showing-detail) .receipt-detail{display:none}.receipt-master,.receipt-detail,.receipt-list{max-height:none;overflow:visible;overscroll-behavior:auto}.receipt-detail{padding:10px}.detail-toolbar{display:flex;flex-wrap:wrap;gap:8px}.detail-toolbar .back-to-list{display:inline-flex;align-items:center;margin-right:auto}.detail-toolbar h2{display:none}.detail-toolbar .app-link{white-space:nowrap;padding:0 4px}.detail-toolbar .actions{flex:1 1 100%;display:grid;grid-template-columns:1fr 1fr}.receipt-paper{width:100%;padding:14px;border-radius:10px}.form-grid{grid-template-columns:1fr}.form-field.full{grid-column:auto}.products{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.product{border-radius:16px}.product-main{padding:10px;gap:5px}.product-title{font-size:.9rem}.product-foot{flex-direction:column;align-items:stretch;gap:2px}.price{justify-items:start;text-align:left}.saving{top:7px;left:7px}}
  @media(max-width:420px){.tabs{margin-inline:-12px;padding-inline:12px}.receipt-row{padding:10px}.receipt-date{font-size:.86rem}.receipt-total{font-size:.9rem}.receipt-paper{padding:16px}.receipt-head,.receipt-line-detail,.receipt-grand{grid-template-columns:minmax(0,1fr) 44px minmax(64px,auto);gap:6px}.receipt-vat{font-size:.66rem;gap:5px 4px}.product-media{height:135px}}
  @media(prefers-reduced-motion:reduce){*,*:before,*:after{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
`;

const el = (tag, text, cls) => {
  const item = document.createElement(tag);
  if (text !== undefined && text !== null) item.textContent = String(text);
  if (cls) item.className = cls;
  return item;
};
const button = (text, fn, cls = "btn") => {
  const item = el("button", text, cls);
  item.type = "button";
  item.addEventListener("click", fn);
  return item;
};
const safeActionUrl = (value) => {
  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname === "www.action.com" ? url.href : null;
  } catch { return null; }
};
const productKey = (item) => String(item.article_code || item.ean || item.url || item.title || "");
// Action.com serves its product photos from Cloudinary; the width is part of the path.
const ACTION_IMAGE = /^(https:\/\/asset\.action\.com\/image\/upload\/t_digital_product_image\/)w_\d+(\/[^?#]+)$/;
const IMAGE_WIDTHS = [256, 640];
const productImageSources = (value) => {
  const url = String(value || "");
  if (!/^https:\/\//i.test(url)) return null;
  const match = ACTION_IMAGE.exec(url);
  if (!match) return { src: url };
  const sized = (width) => `${match[1]}w_${width}${match[2]}`;
  return { src: sized(640), srcset: IMAGE_WIDTHS.map((width) => `${sized(width)} ${width}w`).join(", ") };
};
// Material Design "shopping-outline" icon, shown while a product has no photo.
const BAG_ICON = "M19 6H17C17 3.2 14.8 1 12 1S7 3.2 7 6H5C3.9 6 3 6.9 3 8V20C3 21.1 3.9 22 5 22H19C20.1 22 21 21.1 21 20V8C21 6.9 20.1 6 19 6M12 3C13.7 3 15 4.3 15 6H9C9 4.3 10.3 3 12 3M19 20H5V8H19V20M12 12C10.3 12 9 10.7 9 9H7C7 11.8 9.2 14 12 14S17 11.8 17 9H15C15 10.7 13.7 12 12 12Z";
const placeholderIcon = () => {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("placeholder");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", BAG_ICON);
  svg.append(path);
  return svg;
};
const hasRegularPrice = (item) => item.price != null && item.regular_price != null && Number(item.regular_price) > Number(item.price);
// Rounded saving in percent; 0 when there is no usable regular price.
const savingPercent = (item) => hasRegularPrice(item) ? Math.round((1 - Number(item.price) / Number(item.regular_price)) * 100) : 0;
// Phones show the receipt list and a single receipt one after the other (see the
// max-width:700px rules above); wider screens show both side by side.
const COMPACT_LAYOUT = "(max-width: 700px)";
const isCompactLayout = () => Boolean(window.matchMedia?.(COMPACT_LAYOUT).matches);
const receiptKey = (row) => `${row?.entry_id}:${row?.receipt_id}`;
const folded = (value) => String(value || "").toLocaleLowerCase().replaceAll("ß", "ss");
const errorText = (error) => {
  const status = error?.status ?? error?.statusCode ?? error?.status_code ?? error?.response?.status;
  const candidates = [error, error?.message, error?.body, error?.response?.body, error?.error];
  for (const candidate of candidates) {
    if (typeof candidate === "string" && candidate.trim()) {
      const message = candidate.trim();
      return status && !/\b\d{3}\b/.test(message) ? `${message} (HTTP ${status})` : message;
    }
    if (candidate && typeof candidate === "object") {
      for (const key of ["message", "error", "reason", "detail", "text"]) {
        const value = candidate[key];
        if (typeof value === "string" && value.trim()) {
          const message = value.trim();
          return status && !/\b\d{3}\b/.test(message) ? `${message} (HTTP ${status})` : message;
        }
      }
    }
  }
  if (status) return `HTTP ${status}`;
  try { return JSON.stringify(error); } catch { return "Unknown error"; }
};

class ActionComPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._tab = "new";
    this._profile = "all";
    this._sort = "name";
    this._week = "current_week";
    this._productQuery = "";
    this._receiptQuery = "";
    this._receiptRows = [];
    this._receiptsLoaded = false;
    this._receiptsLoading = false;
    this._selectedReceipt = null;
    this._receiptDetail = null;
    this._job = null;
    this._jobGeneration = 0;
    this._categories = new Set();
    this._categoryFilter = "";
    this._profileEditor = false;
    this._profileDraft = null;
    this._expandedCategories = new Set();
    this._error = "";
    this._receiptHost = null;
    this._language = "en";
    this._refreshing = false;
    this._clearConfirmOpen = false;
    this._clearingReceipts = false;
    this._bootstrapAttempted = false;
    this._bootstrapTimer = null;
    this._bootstrapWaitAttempts = 0;
    this._panelReadyAnnounced = false;
  }

  set hass(value) {
    this._hass = value;
    this._language = (value?.language || "en").split("-")[0];
    this.toggleAttribute("dark-theme", Boolean(value?.themes?.darkMode));
    if (this._receiptHost) this._receiptHost.hass = value;
    this._scheduleBootstrap();
  }

  get hass() { return this._hass; }

  connectedCallback() {
    this._t = copy[this._language] || copy.en;
    if (customElements.get("action-receipts-card")) {
      const ReceiptHost = customElements.get("action-receipts-card");
      this._receiptHost = new ReceiptHost();
      this._receiptHost.className = "modal-host";
      this._receiptHost.inert = true;
      this._receiptHost.setConfig({ modal_only: true, page_size: 1 });
      if (this._hass) this._receiptHost.hass = this._hass;
    }
    this.render();
    this._scheduleBootstrap();
  }

  disconnectedCallback() {
    clearTimeout(this._bootstrapTimer);
    this._bootstrapTimer = null;
    this._jobGeneration++;
    if (this._job?.job_id) this.api("POST", { action: "cancel_search", job_id: this._job.job_id }).catch(() => {});
    this._receiptHost?.closeQr?.();
  }

  _scheduleBootstrap() {
    if (!this.isConnected || this._bootstrapAttempted || this._loading) return;
    // Older HA frontends occasionally attach `hass` before exposing callApi on
    // custom panels.  The authenticated same-origin REST fallback in api()
    // keeps the panel usable instead of leaving an empty shell forever.
    if (this._hass && (this._hass.callApi || window.fetch)) {
      this._bootstrapWaitAttempts = 0;
      console.debug("[Action.com panel] starting bootstrap", {
        apiReady: Boolean(this._hass.callApi),
        restFallback: !this._hass.callApi,
      });
      this._announcePanelReady();
      this.loadData();
      return;
    }
    if (this._bootstrapWaitAttempts++ >= 40) {
      this._error = "Home Assistant API is not ready.";
      this.render();
      return;
    }
    clearTimeout(this._bootstrapTimer);
    this._bootstrapTimer = setTimeout(() => {
      this._bootstrapTimer = null;
      this._scheduleBootstrap();
    }, 250);
  }

  _announcePanelReady() {
    if (this._panelReadyAnnounced) return;
    this._panelReadyAnnounced = true;
    this.api("POST", { action: "panel_ready", element: PANEL_ELEMENT })
      .then(() => console.info("[Action.com panel] ready handshake accepted"))
      .catch((error) => {
        this._panelReadyAnnounced = false;
        console.debug("[Action.com panel] ready handshake unavailable", error?.message || error);
      });
  }

  get t() { return copy[this._language] || copy.en; }

  async api(method, params) {
    if (!this._hass && !window.fetch) throw new Error("Home Assistant API is not ready.");
    const verb = String(method || "GET").toUpperCase();
    const query = new URLSearchParams(Object.entries(params || {})
      .filter(([, value]) => value !== undefined && value !== null)
      .map(([key, value]) => [key, String(value)]));
    const restApi = async () => {
      let url = `/api/${API}`;
      const init = { method: verb, credentials: "same-origin", headers: {} };
      const accessToken = this._hass?.auth?.data?.access_token
        || this._hass?.auth?.accessToken
        || this._hass?.auth?.token;
      if (accessToken) init.headers.Authorization = `Bearer ${accessToken}`;
      if (verb === "GET") {
        if (query.size) url += `?${query}`;
      } else {
        init.headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(params || {});
      }
      const response = await window.fetch(url, init);
      const text = await response.text();
      let payload = null;
      try { payload = text ? JSON.parse(text) : null; } catch { payload = text; }
      if (!response.ok) {
        const message = typeof payload === "string" ? payload : payload?.message || response.statusText;
        const error = new Error(message || `Request failed (${response.status})`);
        error.status = response.status;
        error.body = payload;
        throw error;
      }
      return payload;
    };
    try {
      if (this._hass?.callApi) {
        // HA's callApi serializes its third argument as a request body. GET
        // bodies are rejected by fetch, so encode read-only parameters in the
        // URL and leave the body empty.
        const path = verb === "GET" && query.size ? `${API}?${query}` : API;
        return await this._hass.callApi(verb, path, verb === "GET" ? undefined : params);
      }
      return await restApi();
    } catch (error) {
      const status = error?.status ?? error?.statusCode ?? error?.status_code ?? error?.response?.status ?? null;
      const body = error?.body ?? error?.response?.body ?? null;
      console.error("[Action.com panel] API request failed", {
        method,
        action: params?.action || "unknown",
        status,
        message: error?.message || String(error),
        response: typeof body === "string" ? body.slice(0, 1200) : body,
      });
      if (status && error instanceof Error && !/\b\d{3}\b/.test(error.message)) {
        error.message = `${error.message} (HTTP ${status})`;
      }
      throw error;
    }
  }

  async loadData() {
    if (this._loading) return;
    if (!this._hass && !window.fetch) {
      this._bootstrapAttempted = false;
      this._error = "Home Assistant API is not ready.";
      this.render();
      return;
    }
    this._bootstrapAttempted = true;
    this._loading = true;
    this._error = "";
    this.render();
    try {
      const payload = await this.api("GET", { action: "bootstrap" });
      if (!payload || typeof payload !== "object" || !Array.isArray(payload.entries)) {
        throw new Error("Action.com panel returned an invalid bootstrap payload.");
      }
      this._data = payload;
      const diagnostics = payload.diagnostics || {};
      console.info("[Action.com panel] bootstrap loaded", {
        configured: diagnostics.configured_entry_count ?? payload.configured_entry_count ?? 0,
        loaded: diagnostics.loaded_entry_count ?? payload.entries.length,
        pending: diagnostics.pending_entry_count ?? payload.pending_entry_count ?? 0,
        newArrivals: diagnostics.new_arrival_count ?? 0,
        weeklyDeals: diagnostics.weekly_deal_count ?? 0,
        categories: diagnostics.category_count ?? 0,
        receipts: diagnostics.receipt_count ?? (payload.receipts || []).length,
        authenticatedEntries: diagnostics.authenticated_entries || [],
      });
      this._receiptRows = [...(this._data.receipts || [])];
      this._receiptsLoaded = false;
      if (this._selectedReceipt && !this._receiptRows.some((row) => row.entry_id === this._selectedReceipt.entry_id && row.receipt_id === this._selectedReceipt.receipt_id)) {
        this._selectedReceipt = null;
        this._receiptDetail = null;
      }
    } catch (error) {
      this._error = errorText(error);
    } finally {
      this._loading = false;
      this.render();
    }
  }

  async refresh(receipts = false, refreshImages = false) {
    if (this._refreshing) return;
    if (!this._data) return this.loadData();
    this._refreshing = true;
    this._error = "";
    this.render();
    try {
      await this.api("POST", { action: "refresh", receipts, refresh_images: refreshImages });
      await this.loadData();
      if (receipts && this._tab === "receipts") await this.loadReceiptSummaries();
    } catch (error) {
      this._error = errorText(error);
    } finally {
      this._refreshing = false;
      this.render();
    }
  }

  render() {
    if (!this.shadowRoot || !this.isConnected) return;
    const focused = this.shadowRoot.activeElement;
    const focusKey = focused?.dataset?.focusKey;
    const selection = focused?.type === "search" ? [focused.selectionStart, focused.selectionEnd] : null;
    this._t = this.t;
    const root = document.createElement("div");
    const entryCount = this._data?.entries?.length || 0;
    const shopStatus = this._data
      ? entryCount
        ? [`${entryCount} ${entryCount === 1 ? this.t.shop : this.t.shops}`, this.updatedLabel()].filter(Boolean).join(" · ")
        : this._data.pending_entry_count
          ? this.t.pendingEntries
          : this.t.noEntries
      : this._loading
        ? (this._language === "de" ? "Ländershops werden geladen …" : "Loading storefronts …")
        : (this._language === "de" ? "Verbindung fehlgeschlagen" : "Connection failed");
    root.innerHTML = `<style>${css}</style><main class="app"><header class="top"><div class="brand"><div class="brand-mark"><img src="/action_eu_discounter/brand/icon.png?v=2026.12.23.1" alt="Action.com"></div><div><h1>${this.t.title}</h1><div class="sub">${shopStatus}</div></div></div><div class="top-actions"><button class="icon-btn" data-refresh type="button" title="${this.t.refresh}" aria-label="${this.t.refresh}">${this._refreshing ? "⟳ …" : "⟳"}</button></div></header><nav class="tabs" role="tablist"></nav><section class="content" id="content"></section></main>`;
    this.shadowRoot.replaceChildren(...root.childNodes);
    const sidebarToggle = button("☰", () => {
      this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
    }, "icon-btn menu-toggle");
    sidebarToggle.dataset.sidebarToggle = "";
    sidebarToggle.setAttribute("aria-label", this._language === "de" ? "Home Assistant-Menü öffnen" : "Open Home Assistant menu");
    this.shadowRoot.querySelector(".top")?.prepend(sidebarToggle);
    const nav = this.shadowRoot.querySelector(".tabs");
    const tabs = [["new", this.t.new], ["deals", this.t.deals]];
    if (this._data?.receipts_available) tabs.push(["receipts", this.t.receipts]);
    for (const [id, label] of tabs) {
      const tab = button(label, () => { this._tab = id; this._profile = "all"; this.render(); }, "tab" + (this._tab === id ? " active" : ""));
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-selected", String(this._tab === id));
      nav.append(tab);
    }
    this.shadowRoot.querySelector("[data-refresh]").addEventListener("click", () => this.refresh(false, true));
    const content = this.shadowRoot.querySelector("#content");
    if (!this._data) {
      const state = el("div", undefined, "empty");
      state.append(el("div", this._loading ? this.t.loading : `${this.t.error}: ${this._error || this.t.error}`));
      if (!this._loading) state.append(button(this.t.refresh, () => this.refresh(false, true), "btn primary"));
      content.append(state);
    } else if (!this._data.entries?.length) {
      const state = el("div", undefined, "empty");
      state.append(el("div", this._data.pending_entry_count ? this.t.pendingEntries : this.t.noEntries));
      state.append(button(this.t.refresh, () => this.refresh(false, true), "btn primary"));
      content.append(state);
    } else {
      if (this._error) content.append(el("div", `${this.t.error}: ${this._error}`, "notice"));
      if (this._tab === "receipts") this.renderReceipts(content);
      else this.renderProducts(content);
    }
    if (this._clearConfirmOpen) this.renderClearReceiptConfirm();
    if (this._profileEditor) this.renderProfileDialog();
    if (this._receiptHost && !this._receiptHost.isConnected) this.shadowRoot.append(this._receiptHost);
    if (focusKey) {
      const replacement = this.shadowRoot.querySelector(`[data-focus-key="${focusKey}"]`);
      replacement?.focus({ preventScroll: true });
      if (selection && replacement?.setSelectionRange) replacement.setSelectionRange(...selection);
    }
  }

  allProfiles() {
    return (this._data?.entries || []).flatMap((entry) => (entry.profiles || []).map((profile) => ({ ...profile, entry_title: entry.title })));
  }

  productRows(kind) {
    return (this._data?.entries || []).flatMap((entry) => (kind === "new" ? entry.new_arrivals : entry.weekly_deals) || []);
  }

  matchingProfiles(kind) {
    return this.allProfiles().filter((profile) =>
      (kind === "new" ? profile.include_new_arrivals : profile.include_weekly_deals)
      && (profile.enabled !== false || profile.show_in_panel !== false)
    );
  }

  renderProducts(content) {
    const isDeals = this._tab === "deals";
    const kind = isDeals ? "deals" : "new";
    const profiles = this.matchingProfiles(kind);
    const weeks = el("div", undefined, "weeks");
    if (isDeals) {
      weeks.setAttribute("role", "group");
      weeks.setAttribute("aria-label", this.t.scope);
      content.append(weeks);
    }
    if (!profiles.some(p => `${p.entry_id}:${p.profile_id}` === this._profile)) this._profile = "all";
    const toolbar = el("div", undefined, "toolbar");
    const search = el("input", undefined, "field");
    search.setAttribute("aria-label", this.t.searchProducts);
    search.type = "search"; search.placeholder = this.t.searchProducts; search.value = this._productQuery; search.dataset.focusKey = "products";
    search.addEventListener("input", () => { this._productQuery = search.value; clearTimeout(this._productTimer); this._productTimer = setTimeout(() => this.render(), 220); });
    toolbar.append(search);
    const sort = el("select", undefined, "field"); sort.setAttribute("aria-label", this.t.sort);
    const sortOptions = [["name", this.t.name], ["price-asc", this.t.priceUp], ["price-desc", this.t.priceDown]];
    if (this.productRows(this._tab).some(hasRegularPrice)) sortOptions.push(["discount", this.t.discount]);
    if (!sortOptions.some(([value]) => value === this._sort)) this._sort = "name";
    for (const [value, label] of sortOptions) {
      const option = el("option", label); option.value = value; option.selected = this._sort === value; sort.append(option);
    }
    sort.addEventListener("change", () => { this._sort = sort.value; this.render(); });
    toolbar.append(sort);
    // Category membership is only known for categories selected in a product alert.
    const usedCategories = new Set(this.productRows(this._tab).flatMap((item) =>
      [item.category_slug, ...(item.category_slugs || [])].filter(Boolean).map((slug) => `${item.entry_id}:${slug}`)));
    const categories = new Map();
    for (const entry of this._data.entries || []) {
      for (const category of entry.categories || []) {
        if (category.slug && usedCategories.has(`${entry.entry_id}:${category.slug}`)) categories.set(`${entry.entry_id}:${category.slug}`, {
          entry_id: entry.entry_id,
          slug: category.slug,
          name: category.name || category.slug,
          entry_title: entry.title || entry.hreflang,
        });
      }
    }
    const categoryFilter = el("select", undefined, "field");
    categoryFilter.setAttribute("aria-label", this.t.category);
    const allCategories = el("option", this.t.allCategories); allCategories.value = ""; categoryFilter.append(allCategories);
    for (const [key, category] of categories) {
      const option = el("option", this._data.entries.length > 1 ? `${category.entry_title}: ${category.name}` : category.name);
      option.value = key;
      option.selected = this._categoryFilter === key;
      categoryFilter.append(option);
    }
    categoryFilter.addEventListener("change", () => {
      this._categoryFilter = categoryFilter.value;
      this._categories.clear();
      if (this._categoryFilter) {
        const [entryId, ...slugParts] = this._categoryFilter.split(":");
        const slug = slugParts.join(":");
        this._categories.add(`${entryId}:${slug}`);
      }
      this.render();
    });
    if (!categories.has(this._categoryFilter)) { this._categoryFilter = ""; this._categories.clear(); }
    if (categories.size) toolbar.append(categoryFilter);
    toolbar.append(el("span", undefined, "spacer"));
    toolbar.append(button(this.t.manage, () => this.openProfileEditor(), "btn tonal"));
    content.append(toolbar);
    const profileTabs = el("div", undefined, "profile-tabs");
    const tabs = [["all", this.t.all], ...profiles.map((p) => [`${p.entry_id}:${p.profile_id}`, p.display_name])];
    for (const [value, label] of tabs) {
      const profile = profiles.find((item) => `${item.entry_id}:${item.profile_id}` === value);
      const displayLabel = profile?.enabled === false ? `${label} · ${this.t.paused}` : label;
      const tab = button(displayLabel, () => {
        this._profile = value;
        if (isDeals && ["current_week", "next_week"].includes(profile?.deal_scope)) {
          this._week = profile.deal_scope;
        }
        this.render();
      }, "profile-tab" + (this._profile === value ? " active" : ""));
      tab.setAttribute("aria-pressed", String(this._profile === value));
      profileTabs.append(tab);
    }
    content.append(profileTabs);
    const groups = el("div", undefined, "product-groups");
    let rows = this.productRows(this._tab);
    if (this._profile !== "all") {
      const separator = this._profile.lastIndexOf(":");
      const entryId = this._profile.slice(0, separator);
      const allowed = new Set(this._data.entries.find((entry) => entry.entry_id === entryId)?.match_keys?.[this._profile] || []);
      const selectedProfile = profiles.find((item) => `${item.entry_id}:${item.profile_id}` === this._profile);
      rows = selectedProfile?.enabled === false && selectedProfile?.show_in_panel === false
        ? []
        : rows.filter((item) => item.entry_id === entryId && allowed.has(productKey(item))
          && (!isDeals || !selectedProfile?.deal_scope ||
            selectedProfile.deal_scope === "current_and_next_week" ||
            selectedProfile.deal_scope === item.scope));
    }
    const terms = folded(this._productQuery).split(/\s+/).filter(Boolean);
    rows = rows.filter((item) => terms.every((term) => folded([item.title, item.brand, item.description, item.article_code, item.ean].join(" ")).includes(term)));
    rows = rows.filter((item) => !this._categories.size || [item.category_slug, ...(item.category_slugs || [])].some((slug) => this._categories.has(`${item.entry_id}:${slug}`)));
    const sorted = (items) => [...items].sort((a, b) => {
      if (this._sort.startsWith("price")) {
        const ap = Number(a.price), bp = Number(b.price), aKnown = a.price != null && Number.isFinite(ap), bKnown = b.price != null && Number.isFinite(bp);
        if (aKnown !== bKnown) return aKnown ? -1 : 1;
        if (aKnown && ap !== bp) return this._sort === "price-asc" ? ap - bp : bp - ap;
      }
      if (this._sort === "discount" && savingPercent(a) !== savingPercent(b)) return savingPercent(b) - savingPercent(a);
      return String(a.title || "").localeCompare(String(b.title || ""), this._language);
    });
    if (isDeals) {
      for (const [scope, label] of [["current_week", this.t.current], ["next_week", this.t.next]]) {
        const weekly = rows.filter(item => item.is_weekly_deal && item.scope === scope);
        const active = this._week === scope;
        const choice = button(label, () => {
          if (active) return;
          this._week = scope;
          this.render();
          this.shadowRoot.querySelector('.week[aria-pressed="true"]')?.focus({ preventScroll: true });
        }, "week");
        choice.setAttribute("aria-pressed", String(active));
        choice.setAttribute("aria-label", `${label} (${weekly.length})`);
        choice.append(el("span", String(weekly.length)));
        weeks.append(choice);
        if (active && weekly.length) groups.append(this.productGroup(label, sorted(weekly), scope));
      }
    } else {
      const arrivals = sorted(rows.filter((item) => item.is_new));
      if (arrivals.length) groups.append(this.productGroup(this.t.new, arrivals));
    }
    if (!groups.childElementCount) groups.append(el("div", this.t.noProducts, "empty"));
    content.append(groups);
  }

  productGroup(label, rows, scope = "") {
    const section = el("section", undefined, "group");
    const header = el("div", undefined, "group-head");
    const title = el("div");
    title.append(el("h2", label));
    const period = scope ? this.periodLabel(rows) : "";
    if (period) title.append(el("span", period, "muted"));
    header.append(title, el("span", `${rows.length}`, "muted"));
    section.append(header);
    const grid = el("div", undefined, "products");
    for (const item of rows) grid.append(this.productCard(item));
    section.append(grid);
    return section;
  }

  productCard(item) {
    const card = el("article", undefined, "product");
    card.append(this.productMedia(item));
    const body = el("div", undefined, "product-main");
    const url = safeActionUrl(item.url);
    if (url) { const title = el("a", item.title, "product-title"); title.href = url; title.target = "_blank"; title.rel = "noopener noreferrer"; body.append(title); }
    else body.append(el("strong", item.title, "product-title"));
    if (item.description) body.append(el("span", item.description, "product-desc"));
    const foot = el("div", undefined, "product-foot");
    foot.append(el("span", item.article_code || "", "product-code"), this.priceBlock(item));
    body.append(foot);
    card.append(body);
    return card;
  }

  productMedia(item) {
    const media = el("div", undefined, "product-media");
    const sources = productImageSources(item.image_url);
    if (sources) {
      const image = el("img");
      if (sources.srcset) { image.srcset = sources.srcset; image.sizes = "180px"; }
      image.src = sources.src; image.alt = item.title || ""; image.loading = "lazy"; image.decoding = "async"; image.referrerPolicy = "no-referrer";
      image.addEventListener("error", () => image.replaceWith(placeholderIcon()), { once: true });
      media.append(image);
    } else media.append(placeholderIcon());
    const saving = savingPercent(item);
    if (saving > 0) media.append(el("span", new Intl.NumberFormat(this._language, { style: "percent" }).format(-saving / 100), "saving"));
    return media;
  }

  priceBlock(item) {
    const block = el("div", undefined, "price");
    if (item.price === null || item.price === undefined) return block;
    if (hasRegularPrice(item)) {
      const regular = el("s", this.money(item.regular_price, item.currency), "price-regular");
      regular.title = this.t.regularPrice;
      block.append(regular);
    }
    block.append(el("strong", this.money(item.price, item.currency), "product-price" + (item.is_weekly_deal || hasRegularPrice(item) ? " offer" : "")));
    if (item.unit_price) block.append(el("span", item.unit_price, "price-unit"));
    return block;
  }

  periodLabel(rows) {
    const dated = rows.find((item) => item.valid_from && item.valid_to);
    if (!dated) return "";
    try {
      const format = new Intl.DateTimeFormat(this._language, { day: "2-digit", month: "2-digit", timeZone: "UTC" });
      return `${this.t.valid} ${format.format(new Date(`${dated.valid_from}T00:00:00Z`))} – ${format.format(new Date(`${dated.valid_to}T00:00:00Z`))}`;
    } catch { return ""; }
  }

  updatedLabel() {
    const times = (this._data?.entries || []).map((entry) => Date.parse(entry.updated_at || "")).filter(Number.isFinite);
    if (!times.length) return "";
    const updated = new Date(Math.max(...times));
    const sameDay = updated.toDateString() === new Date().toDateString();
    const options = sameDay ? { hour: "2-digit", minute: "2-digit" } : { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" };
    try { return `${this.t.updated} ${new Intl.DateTimeFormat(this._language, options).format(updated)}`; }
    catch { return ""; }
  }

  renderReceipts(content) {
    if (!this._receiptsLoaded && !this._receiptsLoading) this.loadReceiptSummaries();
    const layout = el("div", undefined, "receipt-layout" + (this._selectedReceipt ? " showing-detail" : ""));
    const master = el("section", undefined, "receipt-master");
    const searchForm = el("form", undefined, "receipt-search");
    const input = el("input", undefined, "field"); input.type = "search"; input.placeholder = this.t.searchReceipts; input.value = this._receiptQuery; input.dataset.focusKey = "receipts";
    input.addEventListener("input", () => { this._receiptQuery = input.value; clearTimeout(this._receiptTimer); this._receiptTimer = setTimeout(() => this.startReceiptSearch(), 450); });
    searchForm.append(input, button(this.t.search, () => this.startReceiptSearch(), "btn primary"));
    searchForm.addEventListener("submit", (event) => { event.preventDefault(); this.startReceiptSearch(); });
    master.append(searchForm);
    const receiptActions = el("div", undefined, "receipt-actions");
    receiptActions.append(
      button(this.t.refresh, () => this.refresh(true), "btn"),
      button(this._clearingReceipts ? this.t.clearingReceipts : this.t.clearReceipts,
        () => this.openClearReceiptConfirm(), "btn danger"),
    );
    master.append(receiptActions);
    if (this._receiptsLoading) master.append(el("div", this.t.loading, "progress"));
    if (this._job && !this._job.done) {
      const progress = el("div", `${this.t.progress}: ${this._job.processed_receipts}/${this._job.total_receipts} · ${this._job.scanned_items} ${this.t.article.toLocaleLowerCase()} · ${this.t.scanning}`, "progress");
      master.append(progress);
    }
    const list = el("div", undefined, "receipt-list");
    const rows = this._receiptQuery.trim() && this._job ? this._job.matches || [] : this._receiptRows;
    for (const row of rows) list.append(this.receiptRow(row));
    if (!rows.length) list.append(el("div", this._receiptQuery ? this.t.noReceipts : this.t.emptyReceipts, "empty"));
    master.append(list);
    const detailPane = el("section", undefined, "receipt-detail");
    if (this._selectedReceipt) {
      const selected = rows.find((row) => row.receipt_id === this._selectedReceipt.receipt_id && row.entry_id === this._selectedReceipt.entry_id) || this._selectedReceipt;
      if (this._receiptDetail) this.renderReceiptDetail(detailPane, selected, this._receiptDetail);
      else detailPane.append(el("div", this._loadingReceipt ? this.t.loading : this.t.noSelection, "receipt-empty"));
    } else {
      detailPane.append(el("div", this.t.noSelection, "receipt-empty"));
    }
    layout.append(master, detailPane);
    content.append(layout);
  }

  openClearReceiptConfirm() {
    if (this._clearingReceipts) return;
    this._clearConfirmOpen = true;
    this.render();
  }

  renderClearReceiptConfirm() {
    const overlay = el("div", undefined, "overlay");
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) {
        this._clearConfirmOpen = false;
        this.render();
      }
    });
    const dialog = el("section", undefined, "dialog");
    dialog.setAttribute("role", "alertdialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.append(el("h2", this.t.clearReceipts));
    dialog.append(el("p", this.t.clearReceiptsConfirm, "muted"));
    const footer = el("div", undefined, "dialog-foot");
    footer.append(button(this.t.clearReceiptsCancel, () => {
      this._clearConfirmOpen = false;
      this.render();
    }, "btn"));
    footer.append(button(this.t.clearReceiptsAction, () => this.clearReceiptArchives(), "btn danger"));
    dialog.append(footer);
    overlay.append(dialog);
    this.shadowRoot.append(overlay);
  }

  async clearReceiptArchives() {
    if (this._clearingReceipts) return;
    const jobId = this._job?.job_id;
    this._clearConfirmOpen = false;
    this._clearingReceipts = true;
    ++this._jobGeneration;
    this._job = null;
    this._receiptQuery = "";
    this._selectedReceipt = null;
    this._receiptDetail = null;
    try {
      this.render();
      const result = await this.api("POST", { action: "receipt_delete_all" });
      if (jobId) this.api("POST", { action: "cancel_search", job_id: jobId }).catch(() => {});
      this._receiptRows = [];
      this._receiptsLoaded = true;
      this.render();
      this.showToast(this.t.receiptsCleared);
      console.info("[Action.com panel] local receipt archives cleared", {
        deletedArchives: Number(result?.deleted_archives || 0),
      });
    } catch (error) {
      console.error("[Action.com panel] failed to clear local receipt archives", error);
      this._error = errorText(error);
    } finally {
      this._clearingReceipts = false;
      this.render();
    }
  }

  async loadReceiptSummaries() {
    if (this._receiptsLoaded || this._receiptsLoading) return;
    this._receiptsLoading = true;
    this.render();
    try {
      const result = await this.api("GET", { action: "receipts" });
      this._receiptRows = [...(result.receipts || [])];
      this._receiptsLoaded = true;
      if (!this._receiptRows.some((row) => receiptKey(row) === receiptKey(this._selectedReceipt))) {
        // Wide screens open the newest receipt next to the list; phones start with the list.
        this._selectedReceipt = isCompactLayout() ? null : this._receiptRows[0] || null;
        this._receiptDetail = null;
      }
      if (this._selectedReceipt && !this._receiptDetail) await this.loadReceipt(this._selectedReceipt, false);
    } catch (error) {
      this._error = errorText(error);
      this._receiptsLoaded = true;
    } finally {
      this._receiptsLoading = false;
      this.render();
    }
  }

  receiptRow(row) {
    const active = this._selectedReceipt && this._selectedReceipt.receipt_id === row.receipt_id && this._selectedReceipt.entry_id === row.entry_id;
    const buttonRow = button(undefined, () => this.selectReceipt(row), "receipt-row" + (active ? " active" : ""));
    buttonRow.dataset.receipt = receiptKey(row);
    const line = el("div", undefined, "receipt-mainline");
    const dateTime = [this.formatDate(row.purchase_date), row.purchase_time].filter(Boolean).join(" · ");
    line.append(el("span", `📅 ${dateTime}`, "receipt-date"), el("span", this.money(row.total_amount, row.currency), "receipt-total"));
    buttonRow.append(line);
    const street = row.store_street || (row.store_address ? String(row.store_address).split(",")[0].trim() : "");
    const place = [row.store_city || row.store_name, street].filter(Boolean).join(" · ");
    if (place) buttonRow.append(el("span", `📍 ${place}`, "receipt-place"));
    if (row.archived) buttonRow.append(el("span", this.t.archive, "receipt-source"));
    return buttonRow;
  }

  async selectReceipt(row) {
    this._selectedReceipt = row;
    this._receiptDetail = null;
    this._loadingReceipt = true;
    this.render();
    // On phones the receipt takes the place of the list; start reading at its top.
    if (isCompactLayout()) this.shadowRoot.querySelector(".receipt-layout")?.scrollIntoView({ block: "start" });
    await this.loadReceipt(row, true);
  }

  closeReceipt() {
    const key = receiptKey(this._selectedReceipt);
    this._selectedReceipt = null;
    this._receiptDetail = null;
    this._loadingReceipt = false;
    this.render();
    // Return to the receipt that was open instead of the top of a long list.
    const row = [...this.shadowRoot.querySelectorAll(".receipt-row")].find((item) => item.dataset.receipt === key);
    row?.scrollIntoView({ block: "center" });
  }

  async loadReceipt(row, rerender = true) {
    try {
      const detail = await this.api("GET", {
        action: "receipt", entry_id: row.entry_id, receipt_id: row.receipt_id, include_qr: "true",
      });
      this._receiptHost?._details?.set(row.receipt_id, detail);
      this._receiptHost?._details?.set(`${row.entry_id}:${row.receipt_id}`, detail);
      // A slow answer must not show up under a receipt chosen in the meantime.
      if (receiptKey(row) !== receiptKey(this._selectedReceipt)) return;
      this._receiptDetail = detail;
      this._loadingReceipt = false;
      if (rerender && this._tab === "receipts") this.render();
    } catch (error) {
      this._loadingReceipt = false;
      this._error = errorText(error);
      if (rerender) this.render();
    }
  }

  async startReceiptSearch() {
    const query = this._receiptQuery.trim();
    const generation = ++this._jobGeneration;
    const previousJobId = this._job?.job_id;
    this._job = null;
    if (!query) {
      if (previousJobId) this.api("POST", { action: "cancel_search", job_id: previousJobId }).catch(() => {});
      this.render();
      return;
    }
    this._job = { done: false, processed_receipts: 0, total_receipts: 0, scanned_items: 0, matches: [] };
    this.render();
    try {
      const { job_id: jobId } = await this.api("POST", { action: "search", query });
      if (generation !== this._jobGeneration) {
        this.api("POST", { action: "cancel_search", job_id: jobId }).catch(() => {});
        return;
      }
      this._job.job_id = jobId;
      if (previousJobId) this.api("POST", { action: "cancel_search", job_id: previousJobId }).catch(() => {});
      let done = false;
      while (!done && generation === this._jobGeneration && this.isConnected) {
        const status = await this.api("GET", { action: "search_status", job_id: jobId });
        this._job = status;
        done = Boolean(status.done);
        if (status.matches?.length && !this._selectedReceipt && !isCompactLayout()) this._selectedReceipt = status.matches[0];
        this.render();
        if (!done) await new Promise((resolve) => setTimeout(resolve, 600));
      }
      if (generation === this._jobGeneration && this._job?.matches?.length && !isCompactLayout()) {
        this._selectedReceipt = this._job.matches[0];
        await this.loadReceipt(this._selectedReceipt, false);
      }
    } catch (error) {
      if (generation === this._jobGeneration) {
        this._error = errorText(error);
        this._job = { done: true, matches: [] };
        this.render();
      }
    }
  }

  renderReceiptDetail(container, row, detail) {
    const header = el("div", undefined, "detail-toolbar");
    header.append(button(`← ${this.t.allReceipts}`, () => this.closeReceipt(), "btn back-to-list"));
    const appUrl = safeActionUrl(detail.detail_url || row.detail_url);
    if (appUrl) {
      const appLink = el("a", `↗ ${this.t.app}`, "app-link"); appLink.href = appUrl; appLink.target = "_blank"; appLink.rel = "noopener noreferrer"; header.append(appLink);
    } else header.append(el("span", "", "app-link"));
    header.append(el("h2", this.t.original));
    const actions = el("div", undefined, "actions");
    actions.append(button(`▦ ${this.t.qr}`, () => {
      const host = this._receiptHost;
      if (!host) return;
      host._details.set(row.receipt_id, detail);
      host._details.set(`${row.entry_id}:${row.receipt_id}`, detail);
      host.openQr(row);
    }, "btn"));
    actions.append(button(`↗ ${this.t.openOriginal}`, () => {
      const host = this._receiptHost;
      if (host) host.openOriginal({ ...row, ...detail, entry_id: row.entry_id });
    }, "btn tonal"));
    header.append(actions); container.append(header);

    const paper = el("article", undefined, "receipt-paper");
    const logo = el("div", undefined, "receipt-logo");
    const wordmark = this._receiptHost?.officialWordmark?.();
    if (wordmark) logo.append(wordmark); else logo.append(el("strong", "/// ACTION"));
    paper.append(logo);
    const store = el("div", undefined, "receipt-store");
    store.append(el("strong", detail.store_name || row.store_name || "Action"));
    const address = detail.store_address || [detail.store_street, [detail.store_postal_code, detail.store_city].filter(Boolean).join(" ")].filter(Boolean).join(", ");
    if (address) store.append(el("span", address));
    const dateText = detail.date_time_format || [this.longDate(detail.purchase_date || row.purchase_date), detail.purchase_time || row.purchase_time].filter(Boolean).join(" · ");
    if (dateText) store.append(el("span", dateText));
    paper.append(store);

    const table = el("div", undefined, "receipt-table");
    const th = el("div", undefined, "receipt-head"); th.append(el("span", this.t.article), el("span", this.t.quantity), el("span", this.t.price)); table.append(th);
    let totalQuantity = 0;
    for (const line of detail.items || []) {
      const item = el("div", undefined, "receipt-line-detail");
      const itemCopy = el("div", undefined, "receipt-item-copy"); itemCopy.append(el("span", line.description || ""));
      if (line.article_code || line.ean) itemCopy.append(el("span", line.article_code || line.ean, "receipt-item-code"));
      const quantity = Number(line.quantity ?? 1); if (Number.isFinite(quantity)) totalQuantity += quantity;
      const amount = line.total_price ?? line.unit_price;
      const price = line.formatted_total_price || (amount === null || amount === undefined ? "" : this.money(amount, detail.currency || row.currency));
      item.append(itemCopy, el("span", String(line.quantity ?? 1)), el("span", price, line.is_offer ? "receipt-price-offer" : ""));
      table.append(item);
    }
    const total = el("div", undefined, "receipt-grand");
    total.append(el("strong", this.t.total), el("strong", String(detail.total_quantity ?? totalQuantity)), el("strong", detail.formatted_total_amount || this.money(detail.total_amount ?? row.total_amount, detail.currency || row.currency)));
    table.append(total); paper.append(table);

    const meta = el("div", undefined, "receipt-meta");
    if (detail.receipt_number) this.metaRow(meta, this.t.receiptNo, detail.receipt_number);
    const payment = (detail.payment_methods || []).map((value) => ({ CASH: this._language === "de" ? "Bargeld" : "Cash", CASH_PAYMENT: this._language === "de" ? "Bargeld" : "Cash", CARD: this._language === "de" ? "Karte" : "Card", CARD_PAYMENT: this._language === "de" ? "Karte" : "Card" }[String(value).toUpperCase()] || value)).join(", ");
    if (payment) this.metaRow(meta, this.t.payment, payment);
    if (detail.membership_card_masked) this.metaRow(meta, this.t.customerCard, detail.membership_card_masked);
    if (meta.childElementCount) paper.append(meta);
    if (Array.isArray(detail.vat_breakdown) && detail.vat_breakdown.length) {
      const vat = el("div", undefined, "receipt-vat");
      for (const heading of ["%", this.t.vat, this.t.excluded, this.t.included]) vat.append(el("strong", heading));
      for (const rowVat of detail.vat_breakdown) {
        vat.append(el("span", rowVat.percentage ? `${rowVat.percentage}%` : "—"));
        for (const amount of [rowVat.vat_amount, rowVat.total_excluding_vat, rowVat.total_including_vat]) vat.append(el("span", amount === null || amount === undefined ? "—" : this.money(amount, detail.currency || row.currency)));
      }
      paper.append(vat);
    }
    if (detail.returnable === true && detail.last_return_date) paper.append(el("div", `${this.t.returnUntil}: ${detail.last_return_date}`, "receipt-note"));
    if (detail.returnable === false) paper.append(el("div", this._language === "de" ? "Die Rückgabefrist ist abgelaufen." : "The return period has expired.", "receipt-note"));
    if (detail.barcode_svg) {
      const qr = el("div", undefined, "receipt-qr"); qr.append(el("strong", this._language === "de" ? "QR-Code für Umtausch oder Rückgabe" : "QR code for return or exchange"));
      const image = el("img"); image.src = detail.barcode_svg; image.alt = this.t.qr; image.loading = "lazy"; qr.append(image);
      if (detail.barcode) qr.append(el("span", detail.barcode, "muted")); paper.append(qr);
    }
    paper.append(el("strong", this._language === "de" ? "Vielen Dank für deinen Einkauf und gerne bis bald!" : "Thank you for shopping with us. See you soon!", "receipt-thanks"));
    if (detail.warranty_years !== null && detail.warranty_years !== undefined) paper.append(el("p", `${this.t.warranty}: ${detail.warranty_years}`, "receipt-footer"));
    container.append(paper);
  }

  metaRow(container, label, value) {
    const row = el("div", undefined, "receipt-meta-row"); row.append(el("span", label), el("strong", value)); container.append(row);
  }

  async openProfileEditor(profile = null) {
    const entries = this._data?.entries || [];
    this._profileDraft = profile ? { ...profile, keywords: [...(profile.keywords || [])], categories: [...(profile.categories || [])] } : {
      entry_id: entries[0]?.entry_id || "", profile_id: "", nickname: "", person_entity_id: "",
      keywords: [], categories: [], include_new_arrivals: true, include_weekly_deals: true,
      deal_scope: "current_and_next_week", auto_notify: false, enabled: true, show_in_panel: true,
    };
    this._expandedCategories = new Set();
    this._profileEditor = true;
    this.render();
  }

  renderProfileDialog() {
    const overlay = el("div", undefined, "overlay");
    overlay.addEventListener("click", (event) => { if (event.target === overlay) this.closeProfileEditor(); });
    const dialog = el("section", undefined, "dialog"); dialog.setAttribute("role", "dialog"); dialog.setAttribute("aria-modal", "true");
    const header = el("div", undefined, "dialog-head");
    header.append(el("h2", this._profileDraft.profile_id ? this.t.edit : this.t.add));
    header.append(button("×", () => this.closeProfileEditor(), "icon-btn")); dialog.append(header);
    const form = el("form", undefined, "form-grid");
    const entryField = this.formField(form, this.t.selectEntry, true);
    const entrySelect = el("select", undefined, "field");
    for (const entry of this._data.entries || []) { const option = el("option", entry.title || entry.hreflang); option.value = entry.entry_id; option.selected = entry.entry_id === this._profileDraft.entry_id; entrySelect.append(option); }
    entrySelect.addEventListener("change", () => { this._profileDraft.entry_id = entrySelect.value; this.render(); }); entryField.append(entrySelect);
    const nameField = this.formField(form, this.t.nickname);
    const nameInput = el("input", undefined, "field"); nameInput.value = this._profileDraft.nickname || ""; nameInput.required = !this._profileDraft.person_entity_id; nameInput.addEventListener("input", () => { this._profileDraft.nickname = nameInput.value; }); nameField.append(nameInput);
    const personField = this.formField(form, this.t.person);
    const personSelect = el("select", undefined, "field");
    const noPerson = el("option", this.t.choosePerson); noPerson.value = ""; personSelect.append(noPerson);
    for (const person of this._data.people || []) { const option = el("option", person.name || person.entity_id); option.value = person.entity_id; option.selected = person.entity_id === this._profileDraft.person_entity_id; personSelect.append(option); }
    personSelect.value = this._profileDraft.person_entity_id || ""; personSelect.addEventListener("change", () => { this._profileDraft.person_entity_id = personSelect.value || null; }); personField.append(personSelect);

    const keywordField = this.formField(form, this.t.keywords, true);
    const chips = el("div", undefined, "chips");
    const renderChips = () => { chips.replaceChildren(); for (const [index, keyword] of this._profileDraft.keywords.entries()) { const chip = el("span", undefined, "chip"); chip.append(document.createTextNode(keyword + " ")); chip.append(button("×", () => { this._profileDraft.keywords.splice(index, 1); renderChips(); }, "")); chips.append(chip); } };
    renderChips();
    const keywordRow = el("div", undefined, "keywords-input"); const keyword = el("input", undefined, "field"); keyword.placeholder = this.t.keywordsHint; keyword.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); const value = keyword.value.trim(); if (value && !this._profileDraft.keywords.some((item) => folded(item) === folded(value))) this._profileDraft.keywords.push(value); keyword.value = ""; renderChips(); } }); keywordRow.append(keyword); keywordField.append(chips, keywordRow);

    const watches = this.formField(form, this.t.watch, true); const checks = el("div", undefined, "checks");
    this.addCheck(checks, this.t.newWatch, "include_new_arrivals", this._profileDraft.include_new_arrivals);
    this.addCheck(checks, this.t.dealWatch, "include_weekly_deals", this._profileDraft.include_weekly_deals);
    this.addCheck(checks, this.t.enabled, "enabled", this._profileDraft.enabled !== false);
    this.addCheck(checks, this.t.autoNotify, "auto_notify", this._profileDraft.auto_notify);
    this.addCheck(checks, this.t.showInPanel, "show_in_panel", this._profileDraft.show_in_panel !== false);
    watches.append(checks);
    const scopeField = this.formField(form, this.t.scope);
    const scope = el("select", undefined, "field");
    for (const [value, label] of [["current_and_next_week", this.t.bothWeeks], ["current_week", this.t.currentOnly], ["next_week", this.t.next]]) { const option = el("option", label); option.value = value; option.selected = value === this._profileDraft.deal_scope; scope.append(option); }
    scope.addEventListener("change", () => { this._profileDraft.deal_scope = scope.value; }); scopeField.append(scope);
    const categoryField = this.formField(form, this.t.categories, true);
    categoryField.append(this.categoryTree());
    const help = el("div", this.t.actionHelp, "muted"); help.style.gridColumn = "1/-1"; form.append(help);
    form.addEventListener("submit", async (event) => { event.preventDefault(); await this.saveProfile(); });
    dialog.append(form);
    const footer = el("div", undefined, "dialog-foot");
    if (this._profileDraft.profile_id) footer.append(button(this.t.remove, () => this.removeProfile(), "btn danger")); else footer.append(el("span", ""));
    const right = el("div", undefined, "checks"); right.append(button(this.t.cancel, () => this.closeProfileEditor(), "btn")); right.append(button(this.t.save, () => form.requestSubmit(), "btn primary")); footer.append(right); dialog.append(footer);
    overlay.append(dialog); this.shadowRoot.append(overlay);
  }

  formField(parent, label, full = false) {
    const field = el("div", undefined, "form-field" + (full ? " full" : "")); field.append(el("label", label)); parent.append(field); return field;
  }

  addCheck(parent, label, key, checked) {
    const row = el("label", undefined, "check"); const input = el("input"); input.type = "checkbox"; input.checked = Boolean(checked); input.addEventListener("change", () => { this._profileDraft[key] = input.checked; }); row.append(input, el("span", label)); parent.append(row);
  }

  categoryTree() {
    const selectedEntry = this._data.entries.find((item) => item.entry_id === this._profileDraft.entry_id);
    const categories = selectedEntry?.categories || [];
    const tree = el("div", undefined, "tree");
    const categoryBySlug = new Map(categories.map((item) => [item.slug, item]));
    const parentOf = (item) => {
      if (item.parent_slug && categoryBySlug.has(item.parent_slug)) return item.parent_slug;
      const slash = String(item.slug).lastIndexOf("/");
      return slash > 0 ? String(item.slug).slice(0, slash) : null;
    };
    const children = new Map();
    for (const item of categories) {
      const parent = parentOf(item);
      if (parent) children.set(parent, [...(children.get(parent) || []), item]);
    }
    const roots = categories.filter((item) => !parentOf(item));
    const visited = new Set();
    const descendants = (slug) => {
      const result = [];
      const pending = [slug];
      const seen = new Set();
      while (pending.length) {
        const current = pending.pop();
        if (seen.has(current)) continue;
        seen.add(current);
        const node = categoryBySlug.get(current);
        if (node) result.push(node);
        pending.push(...(children.get(current) || []).map((child) => child.slug));
      }
      return result;
    };
    const addBranch = (item, depth = 0) => {
      if (visited.has(item.slug)) return;
      visited.add(item.slug);
      const branchNode = el("div", undefined, "tree-node");
      const row = el("label", undefined, "tree-row" + (depth ? " child" : ""));
      row.style.setProperty("--tree-indent", `${depth * 22}px`);
      const childItems = (children.get(item.slug) || []).sort((a, b) => String(a.name || a.slug).localeCompare(String(b.name || b.slug), this._language));
      if (childItems.length) {
        const expand = button(this._expandedCategories.has(item.slug) ? "−" : "+", (event) => {
          event.preventDefault();
          event.stopPropagation();
          if (this._expandedCategories.has(item.slug)) this._expandedCategories.delete(item.slug);
          else this._expandedCategories.add(item.slug);
          this.render();
        }, "tree-expand");
        expand.type = "button";
        expand.setAttribute("aria-label", this._expandedCategories.has(item.slug) ? "Unterkategorien einklappen" : "Unterkategorien einblenden");
        expand.setAttribute("aria-expanded", String(this._expandedCategories.has(item.slug)));
        row.append(expand);
      } else {
        row.append(el("span", "", "tree-expand-spacer"));
      }
      const input = el("input"); input.type = "checkbox"; input.dataset.slug = item.slug;
      const branch = descendants(item.slug);
      const selectedCount = branch.filter((node) => this._profileDraft.categories.includes(node.slug)).length;
      input.checked = branch.length > 0 && selectedCount === branch.length;
      input.indeterminate = selectedCount > 0 && selectedCount < branch.length;
      input.addEventListener("change", () => {
        const next = new Set(this._profileDraft.categories);
        for (const node of branch) input.checked ? next.add(node.slug) : next.delete(node.slug);
        this._profileDraft.categories = [...next];
        this.render();
      });
      row.append(input, el("span", item.name || item.slug)); branchNode.append(row);
      if (this._expandedCategories.has(item.slug)) {
        for (const child of childItems) addBranch(child, depth + 1);
      }
      tree.append(branchNode);
    };
    for (const root of [...roots].sort((a, b) => String(a.name || a.slug).localeCompare(String(b.name || b.slug), this._language))) addBranch(root);
    // Keep malformed sitemap nodes reachable without accidentally flattening
    // every child of a collapsed parent into the root list.
    for (const orphan of categories) {
      const parent = parentOf(orphan);
      if (parent && !categoryBySlug.has(parent)) addBranch(orphan);
    }
    if (!roots.length) tree.append(el("div", this.t.selectCategory, "muted"));
    return tree;
  }

  async saveProfile() {
    const draft = this._profileDraft;
    if (!draft.nickname?.trim() && !draft.person_entity_id) { this._error = this._language === "de" ? "Gib einen Namen an oder wähle eine Person." : "Enter a name or choose a person."; this.render(); return; }
    try {
      await this.api("POST", { action: "profile_save", entry_id: draft.entry_id, profile: draft });
      this.closeProfileEditor();
      await this.loadData();
      this.showToast(this.t.profileSaved);
    } catch (error) { this._error = errorText(error); this.render(); }
  }

  async removeProfile() {
    const draft = this._profileDraft;
    if (!window.confirm(this.t.removeConfirm)) return;
    try {
      await this.api("POST", { action: "profile_remove", entry_id: draft.entry_id, profile_id: draft.profile_id });
      this.closeProfileEditor(); await this.loadData(); this.showToast(this.t.profileRemoved);
    } catch (error) { this._error = errorText(error); this.render(); }
  }

  closeProfileEditor() { this._profileEditor = false; this._profileDraft = null; this.render(); }

  showToast(message) {
    const toast = el("div", message, "toast"); this.shadowRoot.append(toast); setTimeout(() => toast.remove(), 2600);
  }

  formatDate(value) {
    if (!value) return "";
    try { return new Intl.DateTimeFormat(this._language, { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`)); }
    catch { return value; }
  }

  longDate(value) {
    if (!value) return "";
    try { return new Intl.DateTimeFormat(this._language, { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T00:00:00Z`)); }
    catch { return value; }
  }

  money(value, currency) {
    if (value === null || value === undefined || value === "") return "";
    try { return new Intl.NumberFormat(this._language, { style: "currency", currency: currency || "EUR" }).format(value); }
    catch { return String(value); }
  }
}

// Home Assistant keeps the custom-element registry alive while navigating
// between sidebar pages. A versioned tag guarantees that a newly installed
// integration release cannot be shadowed by an older ActionComPanel class.
const PANEL_ELEMENT = "action-com-panel-2026-12-23-1";
if (!customElements.get(PANEL_ELEMENT)) customElements.define(PANEL_ELEMENT, ActionComPanel);
// Keep the legacy tag available for an already registered panel until HA
// applies the versioned sidebar configuration.
if (!customElements.get("action-com-panel")) customElements.define("action-com-panel", class extends ActionComPanel {});
