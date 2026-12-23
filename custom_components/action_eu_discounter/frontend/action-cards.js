/* Dependency-free Home Assistant cards. Data is rendered as text, not HTML. */
const DOMAIN = "action_eu_discounter";
const CARD_BRAND = "Action.com Non-Food-Discounter";
const labels = {
  en: ["Weekly deals","Current week","Next week","Search products","Refresh","Receipts","Search receipts","All receipts","Search","No records","Loading…","Error","Details","List","Grid","No preview available","More","Search all receipts","Sign in to see upcoming offers"],
  de: ["Wochenangebote","Aktuelle Woche","Nächste Woche","Produkte suchen","Aktualisieren","Kassenbons","Bonsuche","Alle Kassenbons","Suchen","Keine Einträge","Laden…","Fehler","Details","Liste","Raster","Keine Vorschau verfügbar","Mehr anzeigen","Alle Kassenbons durchsuchen","Anmelden, um kommende Angebote zu sehen"],
  cs: ["Týdenní nabídky","Tento týden","Příští týden","Hledat produkty","Obnovit","Účtenky","Hledat účtenky","Všechny účtenky","Hledat","Žádné záznamy","Načítání…","Chyba","Podrobnosti","Seznam","Mřížka","Náhled není dostupný","Více","Prohledat všechny účtenky","Přihlaste se pro zobrazení nadcházejících nabídek"],
  es: ["Ofertas semanales","Esta semana","Próxima semana","Buscar productos","Actualizar","Recibos","Buscar recibos","Todos los recibos","Buscar","Sin registros","Cargando…","Error","Detalles","Lista","Cuadrícula","Vista previa no disponible","Más","Buscar en todos los recibos","Inicia sesión para ver próximas ofertas"],
  fr: ["Offres de la semaine","Cette semaine","Semaine prochaine","Rechercher des produits","Actualiser","Tickets de caisse","Rechercher des tickets","Tous les tickets","Rechercher","Aucun résultat","Chargement…","Erreur","Détails","Liste","Grille","Aperçu indisponible","Afficher plus","Rechercher dans tous les tickets","Connecte-toi pour voir les offres à venir"],
  it: ["Offerte settimanali","Questa settimana","Prossima settimana","Cerca prodotti","Aggiorna","Scontrini","Cerca scontrini","Tutti gli scontrini","Cerca","Nessun risultato","Caricamento…","Errore","Dettagli","Elenco","Griglia","Anteprima non disponibile","Mostra altro","Cerca in tutti gli scontrini","Accedi per vedere le offerte future"],
  nl: ["Weekacties","Deze week","Volgende week","Producten zoeken","Vernieuwen","Kassabonnen","Bonnen zoeken","Alle bonnen","Zoeken","Geen resultaten","Laden…","Fout","Details","Lijst","Raster","Geen voorbeeld beschikbaar","Meer","Alle kassabonnen doorzoeken","Log in om aankomende aanbiedingen te zien"],
  pl: ["Oferty tygodnia","Ten tydzień","Następny tydzień","Szukaj produktów","Odśwież","Paragony","Szukaj paragonów","Wszystkie paragony","Szukaj","Brak wyników","Ładowanie…","Błąd","Szczegóły","Lista","Siatka","Podgląd niedostępny","Więcej","Przeszukaj wszystkie paragony","Zaloguj się, aby zobaczyć nadchodzące oferty"],
  pt: ["Ofertas semanais","Esta semana","Próxima semana","Pesquisar produtos","Atualizar","Recibos","Pesquisar recibos","Todos os recibos","Pesquisar","Sem resultados","A carregar…","Erro","Detalhes","Lista","Grelha","Pré-visualização indisponível","Mais","Pesquisar todos os recibos","Inicia sessão para ver as próximas ofertas"],
  ro: ["Oferte săptămânale","Săptămâna aceasta","Săptămâna viitoare","Caută produse","Actualizează","Bonuri","Caută bonuri","Toate bonurile","Caută","Niciun rezultat","Se încarcă…","Eroare","Detalii","Listă","Grilă","Previzualizare indisponibilă","Mai multe","Caută în toate bonurile","Autentifică-te pentru ofertele viitoare"],
  sk: ["Týždenné ponuky","Tento týždeň","Budúci týždeň","Hľadať produkty","Obnoviť","Pokladničné doklady","Hľadať doklady","Všetky doklady","Hľadať","Žiadne výsledky","Načítava sa…","Chyba","Podrobnosti","Zoznam","Mriežka","Náhľad nie je dostupný","Viac","Prehľadať všetky doklady","Prihláste sa pre zobrazenie nadchádzajúcich ponúk"],
  hr: ["Tjedne ponude","Ovaj tjedan","Sljedeći tjedan","Pretraži proizvode","Osvježi","Računi","Pretraži račune","Svi računi","Pretraži","Nema rezultata","Učitavanje…","Pogreška","Detalji","Popis","Mreža","Pregled nije dostupan","Više","Pretraži sve račune","Prijavi se za nadolazeće ponude"],
  sl: ["Tedenske ponudbe","Ta teden","Naslednji teden","Iskanje izdelkov","Osveži","Računi","Iskanje računov","Vsi računi","Išči","Ni rezultatov","Nalaganje…","Napaka","Podrobnosti","Seznam","Mreža","Predogled ni na voljo","Več","Preišči vse račune","Prijavite se za prihajajoče ponudbe"],
  bg: ["Седмични оферти","Тази седмица","Следваща седмица","Търсене на продукти","Обнови","Касови бележки","Търсене на бележки","Всички бележки","Търси","Няма резултати","Зареждане…","Грешка","Подробности","Списък","Мрежа","Няма преглед","Още","Търси във всички бележки","Влезте, за да видите предстоящите оферти"]
};
const css = `
  :host {display:block; color:var(--primary-text-color); font-family:inherit;}
  ha-card {overflow:hidden; border-radius:var(--ha-card-border-radius,24px);}
  .body {padding:16px; display:grid; gap:12px;}
  .header {display:flex; align-items:center; gap:12px; justify-content:space-between;flex-wrap:wrap}
  h2 {font-size:1.35rem; margin:0; font-weight:600}
  .toolbar {display:flex; gap:8px; flex-wrap:wrap; align-items:center}
  .chip,button {font:inherit;color:inherit;background:var(--secondary-background-color);
    border:1px solid var(--divider-color); border-radius:20px;padding:9px 13px;cursor:pointer}
  button.primary,.chip.active {background:var(--primary-color);color:var(--text-primary-color,#fff);border-color:transparent}
  button:disabled {opacity:.55;cursor:default}
  input[type=search] {font:inherit;flex:1;min-width:100px;box-sizing:border-box;
    padding:12px 14px;border:1px solid var(--divider-color);border-radius:18px;
    background:var(--secondary-background-color);color:var(--primary-text-color)}
  .records {display:grid;gap:9px;grid-template-columns:1fr}
  .grid {grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr))}
  .item {padding:12px;border-radius:16px;background:var(--secondary-background-color);display:grid;gap:6px;overflow-wrap:anywhere}
  .receipt-item {border:1px solid transparent;cursor:pointer;transition:border-color .15s ease,background-color .15s ease}
  .receipt-item.receipt-expanded {border-color:var(--primary-color)}
  .receipt-toggle {display:grid;grid-template-columns:max-content minmax(0,1fr) auto;grid-template-rows:auto auto;
    align-items:baseline;column-gap:7px;row-gap:6px;width:100%;
    padding:0;border:0;border-radius:0;background:transparent;color:inherit;text-align:left;cursor:pointer}
  .receipt-date-time {grid-column:1;grid-row:1;white-space:nowrap;font-size:.82rem;font-weight:650}
  .receipt-meta-place {grid-column:2;grid-row:1;min-width:0;overflow:hidden;color:var(--secondary-text-color);
    font-size:.82rem;font-weight:500;white-space:nowrap;text-overflow:ellipsis}
  .receipt-subtitle {grid-column:2 / 4;grid-row:2;min-width:0;padding:0;color:var(--secondary-text-color);
    font-size:.8rem;font-weight:400;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .receipt-total {grid-column:3;grid-row:1;display:flex;align-items:center;gap:4px;white-space:nowrap;font-size:1.08rem;font-weight:750}
  .receipt-chevron {color:var(--secondary-text-color);font-size:.9rem;line-height:1}
  .item img {width:100%;height:110px;object-fit:contain;border-radius:10px;background:var(--card-background-color)}
  .row {display:flex;gap:10px;justify-content:space-between;align-items:start}
  .receipt-line {display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:10px;align-items:start;padding:4px 0}
  .line-quantity {min-width:32px;white-space:nowrap;font-variant-numeric:tabular-nums}
  .line-copy {min-width:0}
  .line-title {font-weight:500}
  .line-code {margin-top:2px}
  .line-price {white-space:nowrap;align-self:start}
  .line-price.receipt-offer-price {color:#e77b18;font-weight:700}
  .receipt-search-match > * {text-decoration-line:underline;text-decoration-color:var(--primary-color);
    text-decoration-thickness:1px;text-underline-offset:3px}
  .receipt-document-actions {display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:center;gap:8px;width:100%;padding-top:4px}
  .receipt-document-actions button {max-width:100%;white-space:nowrap}
  .receipt-original-action {justify-self:center}
  .receipt-qr-action {justify-self:end}
  .receipt-search-progress {display:flex;align-items:center;gap:8px;min-height:20px}
  .receipt-search-progress::before {width:8px;height:8px;flex:none;border-radius:50%;background:var(--primary-color);content:"";
    animation:receipt-pulse 1.1s ease-in-out infinite alternate}
  @keyframes receipt-pulse {to{opacity:.35;transform:scale(.72)}}
  @media(max-width:420px){.body{padding:12px}.item{padding:8px}.receipt-toggle{column-gap:2px;row-gap:5px}
    .receipt-total{gap:2px;font-size:.88rem}.receipt-chevron{font-size:.78rem}
    .receipt-date-time,.receipt-meta-place{font-size:.65625rem;letter-spacing:-.02em}.receipt-subtitle{font-size:.72rem}.receipt-document-actions{gap:5px}
    .receipt-document-actions button{padding:8px 9px;font-size:.84rem}}
  .qr-overlay {position:fixed;inset:0;z-index:10000;display:grid;place-items:center;padding:14px;
    background:#fff;color:#15243a}
  .qr-dialog {width:min(94vw,480px);max-height:calc(100dvh - 28px);overflow:auto;box-sizing:border-box;
    padding:clamp(18px,4vw,28px);display:grid;align-content:center;justify-items:center;gap:18px;
    text-align:center;background:linear-gradient(180deg,#f3f7ff 0%,#fff 34%);border:1px solid #dce5f1;
    border-top:5px solid #073c87;border-radius:26px;box-shadow:0 16px 48px rgba(18,45,82,.18)}
  .qr-dialog:fullscreen {width:100%;height:100%;max-height:100%;padding:20px 20px max(20px,env(safe-area-inset-bottom));
    grid-template-rows:auto 4px minmax(0,1fr) auto auto;align-content:stretch;border:0;border-top:6px solid #073c87;
    border-radius:0;box-shadow:none;background:linear-gradient(180deg,#f3f7ff 0%,#fff 36%)}
  .dialog-header {align-items:center;width:100%}
  .dialog-title {margin:0;font-size:clamp(1.2rem,4vw,1.5rem);font-weight:750;color:#12366b}
  .dialog-close {width:44px;height:44px;padding:0;display:grid;place-items:center;border:0;border-radius:50%;
    background:#12366b;color:#fff;font-size:1.8rem;line-height:1;box-shadow:0 3px 10px rgba(18,54,107,.2)}
  .qr-brandbar {width:100%;height:4px;border-radius:999px;background:linear-gradient(90deg,#063b87 0%,#41a7ff 55%,#f3a229 100%)}
  .qr-code {display:block;width:min(76vw,344px);height:auto;aspect-ratio:1/1;min-height:0;box-sizing:border-box;
    object-fit:contain;background:#fff;padding:12px;border:1px solid #e3eaf3;border-radius:20px;
    box-shadow:0 8px 26px rgba(21,51,89,.1)}
  .qr-dialog:fullscreen .qr-code {align-self:center;justify-self:center;width:min(76vw,48vh,410px)}
  .qr-payload {max-width:100%;box-sizing:border-box;padding:10px 14px;overflow-wrap:anywhere;word-break:break-all;
    border-radius:12px;background:#f0f4fa;color:#36465b;font-family:ui-monospace,monospace;font-size:.78rem}
  .qr-note {padding:14px 18px;border-radius:14px;background:#f0f4fa;color:#4b5c70;font-size:.88rem}
  .qr-location {max-width:100%;padding:9px 14px;border:1px solid #e2e8f0;border-radius:999px;
    background:#fff;color:#5a6878;font-size:.88rem}
  .original-dialog {width:min(94vw,480px);max-height:calc(100dvh - 28px);padding:24px}
  .receipt-original-dialog {width:min(96vw,620px);height:min(92dvh,900px);max-height:calc(100dvh - 20px);
    padding:16px;grid-template-rows:auto minmax(0,1fr);align-content:stretch;align-items:stretch;
    justify-items:center;gap:12px;overflow:hidden;text-align:left;background:#eaf0f6;border:0;border-top:0;
    border-radius:22px;box-shadow:0 16px 48px rgba(18,45,82,.2)}
  .receipt-original-dialog:fullscreen {width:100%;height:100%;max-height:100%;padding:12px 12px max(12px,env(safe-area-inset-bottom));
    grid-template-rows:auto minmax(0,1fr);align-content:stretch;gap:10px;overflow:hidden;border:0;border-top:0;
    border-radius:0;box-shadow:none;background:#eaf0f6}
  .original-paper {width:min(100%,520px);min-height:0;max-height:100%;box-sizing:border-box;margin:0 auto;
    padding:clamp(20px,5vw,34px);display:grid;align-content:start;gap:15px;overflow-y:auto;overscroll-behavior:contain;
    background:#fff;color:#171717;border-radius:5px;box-shadow:0 2px 8px rgba(25,45,67,.12);
    font-family:Arial,Helvetica,sans-serif;font-size:clamp(.88rem,3.8vw,.98rem);line-height:1.35}
  /* Keep the official wordmark in its own, intrinsic-sized grid row.  The
     receipt SVG is deliberately sized in the element as well as in CSS: some
     browsers otherwise resolve an SVG with only a viewBox and height:auto to
     zero, which makes the store heading paint over the logo. */
  .original-logo {display:block;justify-self:center;width:min(38vw,180px);height:auto;min-height:34px;aspect-ratio:484/92;margin:0 auto 4px;flex:none}
  .original-dialog-header {min-width:0}
  .original-app-link {display:inline-flex;align-items:center;min-height:44px;color:#12366b;font-size:.9rem;
    font-weight:750;white-space:nowrap;border-bottom:1px solid transparent}
  .original-app-link:hover {border-bottom-color:currentColor}
  .original-header-right {display:flex;align-items:center;gap:10px;min-width:0}
  .original-dialog-header .dialog-title {color:#12366b;font-size:1rem;white-space:nowrap}
  .original-store {display:grid;gap:3px;text-align:center;padding:0 0 10px}
  .original-store strong {font-size:1.02rem}
  .original-store span {font-size:.8rem}
  .original-store .original-address {white-space:pre-line}
  .original-items {display:grid;border-top:1px solid #dedede}
  .original-line {display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(62px,auto);gap:9px;align-items:start;
    padding:11px 0;border-bottom:1px solid #eee}
  .original-table-head {color:#333;font-weight:700;font-size:.78rem}
  .original-quantity {text-align:center;font-variant-numeric:tabular-nums}
  .original-item-copy {display:grid;gap:3px;min-width:0}
  .original-item-code {color:#666;font-size:.78rem}
  .original-offer-price {color:#e77b18;font-weight:700}
  .original-total {display:grid;grid-template-columns:minmax(0,1fr) 48px minmax(62px,auto);gap:9px;
    align-items:center;padding:12px 0;border-top:1px solid #d5d5d5;font-weight:750}
  .original-total strong:last-child {text-align:right}
  .original-meta {display:grid;gap:6px;padding:0 0 6px}
  .original-meta-row {display:flex;justify-content:space-between;align-items:baseline;gap:14px}
  .original-meta-row strong {text-align:right;font-weight:500}
  .original-vat {display:grid;grid-template-columns:.7fr 1fr 1fr 1fr;gap:6px 5px;padding:4px 0;
    color:#7a7a7a;font-size:.67rem}
  .original-vat strong,.original-vat span {text-align:right;font-weight:500}
  .original-vat strong:first-child,.original-vat span:nth-child(4n+1) {text-align:left}
  .original-notice {padding:13px 15px;border:2px solid #5b9848;border-radius:12px;color:#438338;
    font-size:.82rem;line-height:1.38}
  .original-qr {display:grid;justify-items:center;gap:9px;margin:0;text-align:center}
  .original-qr strong {font-size:.88rem}
  .original-qr img {width:min(58vw,300px);height:auto;box-sizing:border-box;padding:12px;background:#fff;
    border:1px solid #edf0f3;border-radius:22px;box-shadow:0 3px 12px rgba(0,0,0,.08)}
  .original-qr-payload {max-width:100%;overflow-wrap:anywhere;word-break:break-all;text-align:center;
    font-size:.75rem;font-variant-numeric:tabular-nums}
  .original-thanks {margin:3px 0 0;text-align:center;font-weight:750}
  .original-footer {margin:0;text-align:center;font-size:.84rem}
  .original-warranty {margin:0;text-align:center;font-size:.75rem}
  @media(max-height:700px){.receipt-original-dialog:fullscreen{gap:7px;padding-top:8px}
    .original-paper{gap:11px;padding:18px;font-size:.86rem}.original-line{padding:8px 0}.original-qr img{width:min(52vw,250px)}}
  .small {font-size:.84rem;color:var(--secondary-text-color)}
  a {color:var(--primary-color);text-decoration:none}
  .error {color:var(--error-color);white-space:pre-wrap}
  .price {font-size:1.2rem;font-weight:700;white-space:nowrap}
  .period {padding:9px 12px;border-radius:15px;background:var(--secondary-background-color)}
  .footer {display:flex;justify-content:center}
  .deal-controls {display:grid;gap:12px;padding:14px;border:1px solid var(--divider-color);container-type:inline-size;
    border-radius:20px;background:var(--card-background-color)}
  .deal-week-tabs {display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px}
  .deal-week-tab {display:flex;justify-content:space-between;align-items:center;gap:8px;min-height:44px;
    border-radius:14px;font-weight:650}
  .deal-week-tab .count {font-size:.78rem;opacity:.82}
  .deal-filters {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .deal-filters input {grid-column:1/-1}
  .deal-filters input,.deal-filters select {width:100%;min-width:0;box-sizing:border-box;font:inherit;color:inherit;
    padding:11px 13px;border:1px solid var(--divider-color);border-radius:14px;background:var(--secondary-background-color)}
  .deal-filters select {font-size:.9rem;padding:10px 24px 10px 11px}
  .deal-filters select:only-of-type {grid-column:1/-1}
  .deal-result-count {display:flex;align-items:center;justify-content:space-between;gap:10px;padding:4px 2px;color:var(--secondary-text-color)}
  .deal-section {display:grid;gap:12px;margin-top:12px}
  .deal-section-head {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
    padding:14px 16px;border:1px solid var(--divider-color);border-radius:18px;
    background:linear-gradient(115deg,var(--secondary-background-color),var(--card-background-color))}
  .deal-section-title {display:grid;gap:3px;min-width:0}
  .deal-section-title strong {font-size:1.08rem}
  .deal-section-actions {display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .deal-leaflet {display:inline-flex;align-items:center;gap:6px;padding:8px 12px;border-radius:999px;
    background:var(--primary-color);color:var(--text-primary-color,#fff);font-size:.84rem;font-weight:650}
  .deal-grid {display:grid;grid-template-columns:repeat(auto-fill,minmax(min(205px,100%),1fr));gap:12px}
  .deal-card {padding:0;overflow:hidden;border:1px solid var(--divider-color);border-radius:20px;
    background:var(--card-background-color);display:flex;flex-direction:column;transition:transform .16s ease,box-shadow .16s ease}
  @media(hover:hover){.deal-card:hover {transform:translateY(-2px);box-shadow:0 10px 24px rgba(0,0,0,.1)}}
  .deal-image-shell {position:relative;display:grid;place-items:center;min-height:178px;padding:12px;
    background:linear-gradient(145deg,#f3f6fb,#fbfcfe)}
  .deal-card .deal-image {display:block;width:100%;height:174px;object-fit:contain;background:transparent}
  .deal-image-placeholder {display:grid;place-items:center;width:100%;height:174px;color:#8b9bb0;font-size:2.2rem}
  .deal-week-badge {position:absolute;top:10px;left:10px;padding:6px 9px;border-radius:999px;
    background:#fff;color:#12366b;font-size:.73rem;font-weight:700;box-shadow:0 2px 8px rgba(18,45,82,.12)}
  .deal-copy {display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:8px;flex:1;padding:13px}
  .deal-description {display:-webkit-box;overflow:hidden;-webkit-box-orient:vertical;-webkit-line-clamp:2;
    color:var(--secondary-text-color);font-size:.8rem;line-height:1.35}
  .deal-price {display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 8px}
  .deal-price .price.offer {color:#e77b18}
  .deal-regular {color:var(--secondary-text-color);font-size:.84rem;font-variant-numeric:tabular-nums}
  .deal-saving {position:absolute;top:10px;right:10px;padding:6px 9px;border-radius:999px;
    background:#e77b18;color:#fff;font-size:.73rem;font-weight:750;font-variant-numeric:tabular-nums}
  .deal-title {display:-webkit-box;overflow:hidden;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow-wrap:anywhere;hyphens:auto;
    color:var(--primary-text-color);font-size:.98rem;font-weight:650;line-height:1.35}
  .deal-card-footer {display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:auto;padding-top:4px}
  .deal-article-code {font-size:.78rem;color:var(--secondary-text-color)}
  .deal-open {display:inline-flex;align-items:center;gap:5px;max-width:55%;font-size:.8rem;font-weight:650;white-space:nowrap}
  .deal-grid.deal-list {grid-template-columns:1fr}
  .deal-grid.deal-list.has-images .deal-card {display:grid;grid-template-columns:minmax(110px,180px) minmax(0,1fr);flex-direction:unset}
  .deal-grid.deal-list.has-images .deal-image-shell {grid-row:1;grid-column:1;min-height:150px}
  .deal-grid.deal-list.has-images .deal-card .deal-image,.deal-grid.deal-list.has-images .deal-image-placeholder {height:140px}
  .deal-grid.deal-list.has-images .deal-copy {grid-row:1;grid-column:2;padding:12px}
  .deal-grid.deal-list:not(.has-images) .deal-card {display:block}
  .deal-grid.deal-list:not(.has-images) .deal-copy {padding:12px}
  /* Dark themes: photos sit on a dimmed, inset plate (same idea as the sidebar panel). */
  :host([dark-theme]) .deal-image-shell {margin:8px 8px 0;border-radius:14px;
    background:radial-gradient(circle at 50% 38%,#e8ecf1,#cdd4dd);isolation:isolate}
  :host([dark-theme]) .deal-grid.deal-list.has-images .deal-image-shell {margin:8px 0 8px 8px}
  :host([dark-theme]) .deal-card .deal-image {mix-blend-mode:multiply}
  .deal-empty {padding:26px 16px;text-align:center;border:1px dashed var(--divider-color);border-radius:18px;color:var(--secondary-text-color)}
  .receipt-breakdown {display:grid;gap:8px;margin-top:4px;padding:12px;border-top:1px solid var(--divider-color);
    border-radius:0 0 12px 12px;background:var(--secondary-background-color)}
  .receipt-breakdown-row {display:flex;justify-content:space-between;gap:12px;font-size:.84rem}
  .receipt-breakdown-row strong {text-align:right}
  .receipt-tax-grid {display:grid;grid-template-columns:.7fr 1fr 1fr 1fr;gap:5px 8px;align-items:center;font-size:.73rem}
  .receipt-tax-grid .tax-head {color:var(--secondary-text-color);font-weight:650}
  .receipt-tax-grid .tax-value {font-variant-numeric:tabular-nums;white-space:nowrap}
  .receipt-grand-total {padding-top:7px;border-top:1px solid var(--divider-color);font-size:1rem;font-weight:750}
  @media(max-width:420px){.deal-grid.deal-list .deal-card{grid-template-columns:100px minmax(0,1fr)}
    .deal-grid.deal-list .deal-image-shell{min-height:118px}.deal-grid.deal-list .deal-card .deal-image,
    .deal-grid.deal-list .deal-image-placeholder{height:110px}.deal-grid.deal-list .deal-copy{padding:10px}
    .receipt-tax-grid{font-size:.65rem;gap:5px 4px}}
`;
const node = (tag, text, cls) => { const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e; };
const button = (title, fn, cls) => {const b=node("button",title,cls);b.type="button";b.addEventListener("click",fn);return b;};
const ACTION_WORDMARK_LETTERS="M204.006 91.715c5.895 0 11.37-4.325 12.229-9.662l3.306-20.483c.116-.719-.384-1.306-1.112-1.306h-18.971c-.727 0-1.418.587-1.534 1.305l-1.529 9.443c-.276 1.72-2.041 3.114-3.942 3.114h-14.202c-1.901 0-3.216-1.394-2.94-3.114l8.023-49.831c.276-1.72 2.042-3.115 3.943-3.115h14.203c1.899 0 3.215 1.394 2.938 3.115l-1.508 9.44c-.115.719.387 1.307 1.114 1.307h18.972c.727 0 1.417-.588 1.532-1.306l3.285-20.483c.859-5.336-3.224-9.663-9.118-9.663h-42.971c-5.896 0-11.372 4.327-12.23 9.663l-11.577 71.915c-.859 5.336 3.223 9.661 9.118 9.661zm89.283-70.98c-.116.717-.806 1.306-1.534 1.306h-16.392c-.728 0-1.418.587-1.534 1.305l-10.79 67.063c-.116.719-.806 1.307-1.534 1.307h-18.97c-.727 0-1.228-.588-1.113-1.307l10.79-67.063c.116-.718-.384-1.305-1.112-1.305h-15.707c-.728 0-1.228-.589-1.112-1.307l3.057-18.952c.116-.718.806-1.306 1.533-1.306h56.364c.727 0 1.228.588 1.112 1.306zm190.335-18.95c.116-.718-.384-1.306-1.112-1.306H463.54c-.727 0-1.417.588-1.533 1.306l-6.723 41.763c-.115.718-.49.78-.832.139l-22.409-42.04c-.342-.642-1.217-1.168-1.945-1.168h-12.043c-.728 0-1.418.588-1.533 1.306L402.254 90.41c-.116.718.385 1.305 1.113 1.305h18.973c.728 0 1.418-.587 1.533-1.305l6.721-41.763c.116-.719.49-.781.833-.14l22.408 42.041c.342.642 1.218 1.167 1.945 1.167h12.045c.728 0 1.417-.587 1.533-1.305zM349.621 70.238c-.276 1.702 1.039 3.081 2.941 3.081h14.203c1.9 0 3.665-1.379 3.942-3.08l8.022-49.285c.276-1.702-1.039-3.081-2.939-3.081h-14.203c-1.901 0-3.665 1.38-3.943 3.081zm.413-69.762h42.972c5.895 0 9.976 4.28 9.117 9.557L390.546 81.16c-.859 5.278-6.334 9.556-12.228 9.556h-42.973c-5.895 0-9.977-4.278-9.117-9.556l11.578-71.127c.858-5.277 6.333-9.557 12.228-9.557m-43.978.003c-.728 0-1.418.588-1.534 1.306L290.255 90.41c-.116.719.385 1.306 1.113 1.306h18.97c.727 0 1.418-.587 1.533-1.306l14.268-88.624c.115-.718-.385-1.306-1.113-1.306zM127.077 21.181l-3.543 22.008c-.116.718-.806 1.306-1.533 1.306h-18.439c-.727 0-1.134-.564-.902-1.254l7.412-22.06c.577-1.72 2.587-3.115 4.487-3.115h9.58c1.899 0 3.215 1.394 2.938 3.115M92.163 10.139 65.181 90.461c-.232.69.174 1.254.902 1.254h18.97c.728 0 1.513-.564 1.745-1.254l9.11-27.121c.233-.69 1.017-1.255 1.745-1.255h21.516c.728 0 1.229.588 1.113 1.306l-4.35 27.019c-.115.718.386 1.305 1.113 1.305h18.971c.728 0 1.418-.587 1.534-1.305l12.922-80.27c.859-5.337-3.223-9.664-9.118-9.664h-35.27c-5.896 0-12.128 4.327-13.921 9.663";
const ACTION_WORDMARK_SLASHES="M47.236 1.723C47.468 1.033 48.253.47 48.98.47h6.036c.728 0 1.134.565.902 1.254L26.11 90.454c-.232.69-1.016 1.254-1.744 1.254H18.33c-.728 0-1.134-.564-.902-1.254zm21.704 0c.23-.69 1.016-1.253 1.744-1.253H81.06c.727 0 1.133.565.901 1.254l-29.806 88.73c-.232.69-1.017 1.254-1.745 1.254H40.033c-.727 0-1.133-.564-.901-1.254zm-34.726 0c.232-.69-.174-1.254-.9-1.254h-1.857c-.9 0-1.295.462-1.584 1.254L.065 90.454c-.231.69.174 1.254.902 1.254h1.86c.877 0 1.294-.408 1.58-1.254z";
function actionWordmark(){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 484 92");
  svg.setAttribute("width","484");svg.setAttribute("height","92");
  svg.setAttribute("role","img");svg.setAttribute("aria-label","Action");svg.setAttribute("class","original-logo");
  for(const pathData of [ACTION_WORDMARK_LETTERS,ACTION_WORDMARK_SLASHES]){
    const path=document.createElementNS("http://www.w3.org/2000/svg","path");path.setAttribute("d",pathData);path.setAttribute("fill","#12366b");svg.append(path);
  }
  return svg;
}
// Action.com serves its product photos from Cloudinary; the width is part of the path.
const ACTION_IMAGE=/^(https:\/\/asset\.action\.com\/image\/upload\/t_digital_product_image\/)w_\d+(\/[^?#]+)$/;
function productImageSources(value){
  const url=String(value||"");if(!/^https:\/\//i.test(url))return null;
  const match=ACTION_IMAGE.exec(url);if(!match)return {src:url};
  const sized=width=>`${match[1]}w_${width}${match[2]}`;
  return {src:sized(640),srcset:[256,640].map(width=>`${sized(width)} ${width}w`).join(", ")};
}
const hasRegularPrice=item=>item.price!=null&&item.regular_price!=null&&Number(item.regular_price)>Number(item.price);
const savingPercent=item=>hasRegularPrice(item)?Math.round((1-Number(item.price)/Number(item.regular_price))*100):0;
function safeLink(url) {try {const u=new URL(url);return u.protocol==="https:" && (u.hostname==="www.action.com" || u.hostname.endsWith(".publications.action.com")) ? u.href:null;}catch{return null;}}
const receiptActionLabels = {
  en: {collapse:"Collapse", qr:"QR code", original:"Show original receipt", originalTitle:"Original receipt", originalLoading:"Loading receipt…", originalError:"The receipt could not be loaded.", article:"Item", quantity:"Qty", price:"Price", source:"Official Action.com receipt data and QR payload.", qrCaption:"QR code for return or exchange", unavailable:"No QR code was supplied for this receipt."},
  de: {collapse:"Einklappen", qr:"QR-Code", original:"Original Bon anzeigen", originalTitle:"Original Bon", originalLoading:"Kassenbon wird geladen…", originalError:"Der Kassenbon konnte nicht geladen werden.", article:"Artikel", quantity:"Menge", price:"Preis", source:"Offizielle Action.com-Bondaten und QR-Payload.", qrCaption:"QR-Code für Umtausch oder Rückgabe", unavailable:"Für diesen Bon wurde kein QR-Code geliefert."},
  cs: {collapse:"Sbalit", qr:"QR kód", original:"Zobrazit originální doklad", originalTitle:"Originální doklad", originalLoading:"Načítání dokladu…", originalError:"Doklad se nepodařilo načíst.", article:"Položka", quantity:"Množství", price:"Cena", source:"Oficiální data dokladu Action.com a QR payload.", qrCaption:"QR kód pro vrácení nebo výměnu", unavailable:"Pro tento doklad nebyl dodán QR kód."},
  es: {collapse:"Contraer", qr:"Código QR", original:"Mostrar recibo original", originalTitle:"Recibo original", originalLoading:"Cargando recibo…", originalError:"No se pudo cargar el recibo.", article:"Artículo", quantity:"Cant.", price:"Precio", source:"Datos oficiales del recibo de Action.com y código QR.", qrCaption:"Código QR para devolución o cambio", unavailable:"Este recibo no contiene un código QR."},
  fr: {collapse:"Réduire", qr:"Code QR", original:"Afficher le ticket original", originalTitle:"Ticket original", originalLoading:"Chargement du ticket…", originalError:"Impossible de charger le ticket.", article:"Article", quantity:"Qté", price:"Prix", source:"Données officielles du ticket Action.com et code QR.", qrCaption:"Code QR pour retour ou échange", unavailable:"Aucun code QR n’a été fourni pour ce ticket."},
  it: {collapse:"Comprimi", qr:"Codice QR", original:"Mostra scontrino originale", originalTitle:"Scontrino originale", originalLoading:"Caricamento scontrino…", originalError:"Impossibile caricare lo scontrino.", article:"Articolo", quantity:"Qtà", price:"Prezzo", source:"Dati ufficiali dello scontrino Action.com e codice QR.", qrCaption:"Codice QR per reso o cambio", unavailable:"Per questo scontrino non è disponibile alcun codice QR."},
  nl: {collapse:"Inklappen", qr:"QR-code", original:"Originele kassabon tonen", originalTitle:"Originele kassabon", originalLoading:"Bon wordt geladen…", originalError:"De bon kon niet worden geladen.", article:"Artikel", quantity:"Aantal", price:"Prijs", source:"Officiële Action.com-bongegevens en QR-code.", qrCaption:"QR-code voor retour of omruiling", unavailable:"Voor deze kassabon is geen QR-code geleverd."},
  pl: {collapse:"Zwiń", qr:"Kod QR", original:"Pokaż oryginalny paragon", originalTitle:"Oryginalny paragon", originalLoading:"Wczytywanie paragonu…", originalError:"Nie udało się wczytać paragonu.", article:"Produkt", quantity:"Ilość", price:"Cena", source:"Oficjalne dane paragonu Action.com i kod QR.", qrCaption:"Kod QR do zwrotu lub wymiany", unavailable:"Dla tego paragonu nie otrzymano kodu QR."},
  pt: {collapse:"Recolher", qr:"Código QR", original:"Mostrar recibo original", originalTitle:"Recibo original", originalLoading:"A carregar o recibo…", originalError:"Não foi possível carregar o recibo.", article:"Artigo", quantity:"Qtd.", price:"Preço", source:"Dados oficiais do recibo Action.com e código QR.", qrCaption:"Código QR para devolução ou troca", unavailable:"Este recibo não forneceu um código QR."},
  ro: {collapse:"Restrânge", qr:"Cod QR", original:"Afișează bonul original", originalTitle:"Bon original", originalLoading:"Se încarcă bonul…", originalError:"Bonul nu a putut fi încărcat.", article:"Articol", quantity:"Cant.", price:"Preț", source:"Datele oficiale ale bonului Action.com și codul QR.", qrCaption:"Cod QR pentru retur sau schimb", unavailable:"Pentru acest bon nu a fost furnizat niciun cod QR."},
  sk: {collapse:"Zbaliť", qr:"QR kód", original:"Zobraziť originálny doklad", originalTitle:"Originálny doklad", originalLoading:"Načítava sa doklad…", originalError:"Doklad sa nepodarilo načítať.", article:"Položka", quantity:"Množstvo", price:"Cena", source:"Oficiálne údaje dokladu Action.com a QR kód.", qrCaption:"QR kód na vrátenie alebo výmenu", unavailable:"Pre tento doklad nebol dodaný QR kód."},
  hr: {collapse:"Sažmi", qr:"QR kod", original:"Prikaži izvorni račun", originalTitle:"Izvorni račun", originalLoading:"Učitavanje računa…", originalError:"Račun nije moguće učitati.", article:"Artikl", quantity:"Kol.", price:"Cijena", source:"Službeni podaci računa Action.com i QR kod.", qrCaption:"QR kod za povrat ili zamjenu", unavailable:"Za ovaj račun nije dostavljen QR kod."},
  sl: {collapse:"Strni", qr:"Koda QR", original:"Prikaži izvirni račun", originalTitle:"Izvirni račun", originalLoading:"Nalaganje računa…", originalError:"Računa ni bilo mogoče naložiti.", article:"Izdelek", quantity:"Kol.", price:"Cena", source:"Uradni podatki računa Action.com in koda QR.", qrCaption:"Koda QR za vračilo ali zamenjavo", unavailable:"Za ta račun QR-koda ni bilo."},
  bg: {collapse:"Свиване", qr:"QR код", original:"Покажи оригиналната бележка", originalTitle:"Оригинална бележка", originalLoading:"Зареждане на касовата бележка…", originalError:"Бележката не може да бъде заредена.", article:"Артикул", quantity:"Кол.", price:"Цена", source:"Официални данни за бележката на Action.com и QR код.", qrCaption:"QR код за връщане или замяна", unavailable:"За тази бележка няма предоставен QR код."},
};
const originalReceiptLabels = {
  en:{quantity:"Quantity",total:"Total",receiptNumber:"Receipt number",payment:"Payment method",customerCard:"Customer card",
    returnAvailable:(days,date)=>`You can exchange or return the items on this receipt at any Action store in the country of purchase${days?` within ${days} ${Number(days)===1?"day":"days"}`:""}${date?`, through ${date}`:""}.`,
    returnExpired:"The return period has expired. Items on this receipt can no longer be exchanged or returned.",
    returnShort:"If you change your mind, you can exchange an item within 8 days of purchase.",
    thanks:"Thank you for shopping with us. See you soon!",warranty:years=>`Our products have a minimum ${years}-year warranty.`},
  de:{quantity:"Anzahl",total:"Gesamt",receiptNumber:"Kassenbon-Nummer",payment:"Zahlungsmethode",customerCard:"Kundenkarte",
    returnAvailable:(days,date)=>`Du kannst die auf diesem Kassenbon aufgeführten Artikel${days?` innerhalb von ${days} ${Number(days)===1?"Tag":"Tagen"}`:""}${date?` bis einschließlich ${date}`:""} in einer beliebigen Action Filiale in dem Land, in dem du deinen Einkauf getätigt hast, umtauschen oder zurückgeben.`,
    returnExpired:"Die Rückgabefrist ist abgelaufen. Du kannst die Artikel auf diesem Kassenbon nicht mehr umtauschen oder zurückgeben.",
    returnShort:"Ist die Freude doch nicht so groß? Dann kannst du den Artikel noch bis zu 8 Tage nach dem Kauf umtauschen.",
    thanks:"Vielen Dank für deinen Einkauf und gerne bis bald!",warranty:years=>`Die Garantie auf unsere Produkte beträgt mindestens ${years} Jahre.`}
};
const receiptDetailsLabels = {
  en:{subtotal:"Subtotal",discount:"Discount",vat:"VAT",excluded:"Excl.",included:"Incl.",total:"Total",receiptNumber:"Receipt no.",payment:"Payment",returnUntil:"Return until",daysLeft:"days left",notReturnable:"Not returnable",warranty:"Warranty"},
  de:{subtotal:"Zwischensumme",discount:"Rabatt",vat:"MwSt.",excluded:"Exkl.",included:"Inkl.",total:"Gesamt",receiptNumber:"Bon-Nr.",payment:"Zahlungsart",returnUntil:"Rückgabe bis",daysLeft:"Tage übrig",notReturnable:"Nicht umtauschbar",warranty:"Garantie"},
  cs:{subtotal:"Mezisoučet",discount:"Sleva",vat:"DPH",excluded:"Bez DPH",included:"Vč. DPH",total:"Celkem",receiptNumber:"Č. účtenky",payment:"Platba",returnUntil:"Vrátit do",daysLeft:"dní zbývá",notReturnable:"Nelze vrátit",warranty:"Záruka"},
  es:{subtotal:"Subtotal",discount:"Descuento",vat:"IVA",excluded:"Sin IVA",included:"Con IVA",total:"Total",receiptNumber:"N.º de recibo",payment:"Pago",returnUntil:"Devolver antes de",daysLeft:"días restantes",notReturnable:"No se puede devolver",warranty:"Garantía"},
  fr:{subtotal:"Sous-total",discount:"Réduction",vat:"TVA",excluded:"HT",included:"TTC",total:"Total",receiptNumber:"Nº de ticket",payment:"Paiement",returnUntil:"Retour avant le",daysLeft:"jours restants",notReturnable:"Non retournable",warranty:"Garantie"},
  it:{subtotal:"Subtotale",discount:"Sconto",vat:"IVA",excluded:"Imponibile",included:"Totale IVA incl.",total:"Totale",receiptNumber:"N. scontrino",payment:"Pagamento",returnUntil:"Restituire entro",daysLeft:"giorni rimanenti",notReturnable:"Non restituibile",warranty:"Garanzia"},
  nl:{subtotal:"Subtotaal",discount:"Korting",vat:"BTW",excluded:"Excl.",included:"Incl.",total:"Totaal",receiptNumber:"Bonnummer",payment:"Betaalwijze",returnUntil:"Retour uiterlijk",daysLeft:"dagen over",notReturnable:"Niet retourneerbaar",warranty:"Garantie"},
  pl:{subtotal:"Suma częściowa",discount:"Rabat",vat:"VAT",excluded:"Netto",included:"Brutto",total:"Razem",receiptNumber:"Nr paragonu",payment:"Płatność",returnUntil:"Zwrot do",daysLeft:"dni pozostało",notReturnable:"Brak możliwości zwrotu",warranty:"Gwarancja"},
  pt:{subtotal:"Subtotal",discount:"Desconto",vat:"IVA",excluded:"Sem IVA",included:"Com IVA",total:"Total",receiptNumber:"N.º do recibo",payment:"Pagamento",returnUntil:"Devolver até",daysLeft:"dias restantes",notReturnable:"Não devolvível",warranty:"Garantia"},
  ro:{subtotal:"Subtotal",discount:"Reducere",vat:"TVA",excluded:"Fără TVA",included:"Cu TVA",total:"Total",receiptNumber:"Nr. bonului",payment:"Plată",returnUntil:"Returnare până la",daysLeft:"zile rămase",notReturnable:"Nereturnabil",warranty:"Garanție"},
  sk:{subtotal:"Medzisúčet",discount:"Zľava",vat:"DPH",excluded:"Bez DPH",included:"S DPH",total:"Spolu",receiptNumber:"Č. dokladu",payment:"Platba",returnUntil:"Vrátiť do",daysLeft:"dní zostáva",notReturnable:"Nemožno vrátiť",warranty:"Záruka"},
  hr:{subtotal:"Međuzbroj",discount:"Popust",vat:"PDV",excluded:"Bez PDV-a",included:"S PDV-om",total:"Ukupno",receiptNumber:"Br. računa",payment:"Plaćanje",returnUntil:"Povrat do",daysLeft:"dana preostalo",notReturnable:"Nije moguće vratiti",warranty:"Jamstvo"},
  sl:{subtotal:"Vmesni seštevek",discount:"Popust",vat:"DDV",excluded:"Brez DDV",included:"Z DDV",total:"Skupaj",receiptNumber:"Št. računa",payment:"Plačilo",returnUntil:"Vrniti do",daysLeft:"dni preostalo",notReturnable:"Vračilo ni mogoče",warranty:"Garancija"},
  bg:{subtotal:"Междинна сума",discount:"Отстъпка",vat:"ДДС",excluded:"Без ДДС",included:"С ДДС",total:"Общо",receiptNumber:"Номер на бележка",payment:"Плащане",returnUntil:"Връщане до",daysLeft:"дни остават",notReturnable:"Не подлежи на връщане",warranty:"Гаранция"},
};
const dealUiLabels = {
  en:{sort:"Sort",nameSort:"Name A–Z",priceUp:"Price low to high",priceDown:"Price high to low",savingSort:"Biggest saving",offers:"offers",view:"View on Action.com",leaflet:"Open leaflet"},
  de:{sort:"Sortierung",nameSort:"Name A–Z",priceUp:"Preis aufsteigend",priceDown:"Preis absteigend",savingSort:"Größte Ersparnis",offers:"Angebote",view:"Action.com ↗",leaflet:"Prospekt öffnen"},
  cs:{sort:"Řadit",nameSort:"Název A–Z",priceUp:"Cena vzestupně",priceDown:"Cena sestupně",savingSort:"Největší sleva",offers:"nabídky",view:"Zobrazit na Action.com",leaflet:"Otevřít leták"},
  es:{sort:"Ordenar",nameSort:"Nombre A–Z",priceUp:"Precio ascendente",priceDown:"Precio descendente",savingSort:"Mayor ahorro",offers:"ofertas",view:"Ver en Action.com",leaflet:"Abrir folleto"},
  fr:{sort:"Trier",nameSort:"Nom A–Z",priceUp:"Prix croissant",priceDown:"Prix décroissant",savingSort:"Plus grosse économie",offers:"offres",view:"Voir sur Action.com",leaflet:"Ouvrir le prospectus"},
  it:{sort:"Ordina",nameSort:"Nome A–Z",priceUp:"Prezzo crescente",priceDown:"Prezzo decrescente",savingSort:"Risparmio maggiore",offers:"offerte",view:"Vedi su Action.com",leaflet:"Apri volantino"},
  nl:{sort:"Sorteren",nameSort:"Naam A–Z",priceUp:"Prijs oplopend",priceDown:"Prijs aflopend",savingSort:"Grootste besparing",offers:"aanbiedingen",view:"Bekijk op Action.com",leaflet:"Folder openen"},
  pl:{sort:"Sortuj",nameSort:"Nazwa A–Z",priceUp:"Cena rosnąco",priceDown:"Cena malejąco",savingSort:"Największa oszczędność",offers:"oferty",view:"Zobacz w Action.com",leaflet:"Otwórz gazetkę"},
  pt:{sort:"Ordenar",nameSort:"Nome A–Z",priceUp:"Preço crescente",priceDown:"Preço decrescente",savingSort:"Maior poupança",offers:"ofertas",view:"Ver na Action.com",leaflet:"Abrir folheto"},
  ro:{sort:"Sortare",nameSort:"Nume A–Z",priceUp:"Preț crescător",priceDown:"Preț descrescător",savingSort:"Cea mai mare economie",offers:"oferte",view:"Vezi pe Action.com",leaflet:"Deschide pliantul"},
  sk:{sort:"Zoradiť",nameSort:"Názov A–Z",priceUp:"Cena vzostupne",priceDown:"Cena zostupne",savingSort:"Najväčšia zľava",offers:"ponuky",view:"Zobraziť na Action.com",leaflet:"Otvoriť leták"},
  hr:{sort:"Sortiraj",nameSort:"Naziv A–Z",priceUp:"Cijena uzlazno",priceDown:"Cijena silazno",savingSort:"Najveća ušteda",offers:"ponude",view:"Pogledaj na Action.com",leaflet:"Otvori letak"},
  sl:{sort:"Razvrsti",nameSort:"Ime A–Ž",priceUp:"Cena naraščajoče",priceDown:"Cena padajoče",savingSort:"Največji prihranek",offers:"ponudbe",view:"Poglej na Action.com",leaflet:"Odpri letak"},
  bg:{sort:"Сортиране",nameSort:"Име А–Я",priceUp:"Цена възходящо",priceDown:"Цена низходящо",savingSort:"Най-голяма отстъпка",offers:"оферти",view:"Виж в Action.com",leaflet:"Отвори брошурата"},
};
class BaseActionCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this._rows=[];this._limit=30;this._loading=false;this._error="";}
  get t(){return labels[(this._hass?.language||"en").split("-")[0]]||labels.en}
  set hass(h){this._hass=h;this.toggleAttribute("dark-theme",Boolean(h?.themes?.darkMode));if(!this._ready&&this._config){this._ready=true;this.render();}}
  setConfig(config){this._config={...config};this._limit=Math.max(1,Number(config.page_size)||30);if(this._hass){this._ready=true;this.render();}}
  getCardSize(){return 5;}
  async service(name,data={}) {
    if(!this._hass)throw Error("Home Assistant unavailable");
    try{
      const response=await this._hass.callWS({type:"call_service",domain:DOMAIN,service:name,return_response:true,
        service_data:{...data,...(data.entry_id||this._config.entry_id?{entry_id:data.entry_id||this._config.entry_id}:{})}});
      return response.response ?? response;
    }catch(error){
      console.error("[Action.com card] Home Assistant service request failed",{
        service:name,code:error?.code||error?.error?.code||null,
        message:error?.message||error?.error?.message||String(error),
      });
      throw error;
    }
  }
  money(v,c){if(v===null||v===undefined||v==="")return "";try{return new Intl.NumberFormat(this._hass.language,{style:"currency",currency:c||"EUR"}).format(v)}catch{return String(v)}}
  date(v){if(!v)return "";try{return new Intl.DateTimeFormat(this._hass.language,{dateStyle:"medium",timeZone:"UTC"}).format(new Date(v))}catch{return v}}
  frame(title){this.closeQr?.();this.shadowRoot.replaceChildren();const st=node("style",css),card=node("ha-card"),body=node("div",undefined,"body"),header=node("div",undefined,"header");header.append(node("h2",title));body.append(header);card.append(body);this.shadowRoot.append(st,card);return {body,header}}
  error(body){if(this._loading)body.append(node("div",this.t[10],"small"));if(this._error)body.append(node("div",this.t[11]+": "+this._error,"error"));}
  async run(fn){if(this._loading)return;this._loading=true;this._error="";this.render();try{await fn()}catch(e){this._error=e.message||String(e)}finally{this._loading=false;this.render()}}
  more(body,total){if(total>this._limit){const row=node("div",undefined,"footer");row.append(button(this.t[16]+" ("+this._limit+"/"+total+")",()=>{this._limit+=Number(this._config.page_size)||30;this.render()}));body.append(row)}}
}
class ActionDealsCard extends BaseActionCard {
  static getStubConfig(){return {type:"custom:action-weekly-deals-card",show_images:true,page_size:30,layout:"grid"};}
  setConfig(c){this._current=c.current!==false;this._next=c.next!==false;this._layout=c.layout==="list"?"list":"grid";this._sort=this._sort||"name";super.setConfig(c)}
  set hass(h){super.hass=h;if(this._ready&&!this._started){this._started=true;this.load()}}
  load({refresh=false}={}){return this.run(async()=>{if(refresh)await this.service("refresh_data",{refresh_images:true});const r=await this.service("weekly_deals_list");this._rows=r.items||[];this._periods=r.periods||{};this._sources=r.sources||{};this._counts=r.offer_counts_by_week||{};this._authed=!!r.is_authenticated})}
  // Show next-week data whenever it is already available in the catalog. The
  // public preview/leaflet can provide it even if receipt authentication failed.
  get _hasNextOffers(){return Number(this._counts?.next_week||0)>0||this._rows.some(x=>x.scope==="next_week")}
  get _nextEffective(){return this._next&&(this._authed||this._hasNextOffers)}
  get _nextLocked(){return this._next&&!this._authed&&!this._hasNextOffers}
  get dealsUi(){return dealUiLabels[(this._hass?.language||"en").split("-")[0]]||dealUiLabels.en}
  render(){
    if(!this._config||!this._hass)return;
    const t=this.t,ui=this.dealsUi,{body,header}=this.frame(this._config.title||CARD_BRAND+" · "+t[0]);
    header.append(button(t[4],()=>this.load({refresh:true}),"primary"));
    this.error(body);

    const controls=node("div",undefined,"deal-controls"),weekTabs=node("div",undefined,"deal-week-tabs");
    const weekTab=(label,count,active,disabled,onClick)=>{
      const b=button("",onClick,"deal-week-tab chip"+(active?" active":""));
      b.disabled=disabled;b.setAttribute("aria-pressed",String(active));
      b.append(node("span",label),node("span",String(count),"count"));return b;
    };
    const currentCount=this._counts?.current_week??this._rows.filter(x=>x.scope==="current_week").length;
    const nextCount=this._counts?.next_week??this._rows.filter(x=>x.scope==="next_week").length;
    weekTabs.append(
      weekTab(t[1],currentCount,this._current,false,()=>{this._current=!this._current;this.render()}),
      weekTab(this._nextLocked?(t[2]+" 🔒"):t[2],nextCount,this._nextEffective,this._nextLocked,()=>{if(!this._nextLocked){this._next=!this._next;this.render()}}),
    );
    controls.append(weekTabs);

    const filters=node("div",undefined,"deal-filters"),input=node("input");
    input.type="search";input.placeholder=t[3];input.value=this._query||"";input.setAttribute("aria-label",t[3]);
    input.addEventListener("input",()=>{this._query=input.value;draw()});filters.append(input);
    const sort=node("select");sort.setAttribute("aria-label",ui.sort);
    const sortOptions=[["name",ui.nameSort],["price-asc",ui.priceUp],["price-desc",ui.priceDown],["saving",ui.savingSort]];
    if(!sortOptions.some(([value])=>value===this._sort))this._sort="name";
    for(const [value,label] of sortOptions){const option=node("option",label);option.value=value;sort.append(option)}
    sort.value=this._sort;sort.addEventListener("change",()=>{this._sort=sort.value;draw()});filters.append(sort);
    controls.append(filters);body.append(controls);
    if(this._nextLocked)body.append(node("div",t[18]||"Sign in to see upcoming offers.","small"));

    const results=node("div",undefined,"deal-results");body.append(results);
    const draw=()=>{
      results.replaceChildren();
      const lang=this._hass.language,q=(this._query||"").toLocaleLowerCase(lang);
      let rows=this._rows.filter(x=>
        (x.scope==="current_week"?this._current:x.scope==="next_week"?this._nextEffective:false)
        &&[x.title,x.brand,x.description,x.article_code,x.ean].some(v=>String(v||"").toLocaleLowerCase(lang).includes(q))
      );
      // Products without a price go last in both price orders.
      const byTitle=(a,b)=>String(a.title||"").localeCompare(String(b.title||""),lang);
      const known=x=>x.price!=null&&Number.isFinite(Number(x.price));
      const byPrice=direction=>(a,b)=>(known(b)-known(a))||(known(a)&&known(b)?direction*(Number(a.price)-Number(b.price)):0)||byTitle(a,b);
      const sorters={name:byTitle,"price-asc":byPrice(1),"price-desc":byPrice(-1),saving:(a,b)=>savingPercent(b)-savingPercent(a)||byTitle(a,b)};
      rows.sort(sorters[this._sort]||byTitle);
      const count=node("div",undefined,"deal-result-count");
      count.append(node("strong",rows.length+" "+ui.offers));
      results.append(count);
      if(!rows.length){
        if(!this._loading)results.append(node("div",t[9],"deal-empty"));
        return;
      }
      for(const key of ["current","next"]){
        if((key==="current"&&!this._current)||(key==="next"&&!this._nextEffective))continue;
        const scope=key==="current"?"current_week":"next_week",weekRows=rows.filter(x=>x.scope===scope);
        if(!weekRows.length)continue;
        const period=this._periods?.[key]||{},section=node("section",undefined,"deal-section");
        const sectionHead=node("div",undefined,"deal-section-head"),title=node("div",undefined,"deal-section-title");
        title.append(node("strong",key==="current"?t[1]:t[2]));
        const range=period.label||[period.valid_from&&this.date(period.valid_from),period.valid_to&&this.date(period.valid_to)].filter(Boolean).join(" – ");
        if(range)title.append(node("span",range,"small"));
        sectionHead.append(title);
        const actions=node("div",undefined,"deal-section-actions");
        actions.append(node("span",weekRows.length+" "+ui.offers,"small"));
        const leaflet=safeLink(period.leaflet_url);
        if(leaflet){const link=node("a",ui.leaflet+" →","deal-leaflet");link.href=leaflet;link.target="_blank";link.rel="noopener noreferrer";actions.append(link)}
        sectionHead.append(actions);section.append(sectionHead);

        const grid=node("div",undefined,"deal-grid"+(this._layout==="list"?" deal-list":"")+(this._config.show_images!==false?" has-images":""));
        for(const product of weekRows.slice(0,this._limit)){
          const item=node("article",undefined,"deal-card"),hasImage=this._config.show_images!==false;
          if(hasImage){
            const media=node("div",undefined,"deal-image-shell");
            media.append(node("span",key==="current"?t[1]:t[2],"deal-week-badge"));
            const saving=savingPercent(product);
            if(saving>0){let label="−"+saving+" %";try{label=new Intl.NumberFormat(lang,{style:"percent"}).format(-saving/100)}catch{}media.append(node("span",label,"deal-saving"))}
            const sources=productImageSources(product.image_url);
            if(sources){const image=node("img");image.className="deal-image";if(sources.srcset){image.srcset=sources.srcset;image.sizes="180px"}image.src=sources.src;image.loading="lazy";image.decoding="async";image.referrerPolicy="no-referrer";image.alt=product.title||"";image.addEventListener("error",()=>image.replaceWith(node("div","🛍️","deal-image-placeholder")),{once:true});media.append(image)}
            else media.append(node("div","🛍️","deal-image-placeholder"));
            item.append(media);
          }
          const copy=node("div",undefined,"deal-copy");
          const productUrl=safeLink(product.url);
          if(productUrl){const titleLink=node("a",product.title,"deal-title");titleLink.href=productUrl;titleLink.target="_blank";titleLink.rel="noopener noreferrer";copy.append(titleLink)}
          else copy.append(node("strong",product.title,"deal-title"));
          if(product.description)copy.append(node("span",product.description,"deal-description"));
          if(product.price!==null&&product.price!==undefined){
            const price=node("div",undefined,"deal-price");
            price.append(node("strong",this.money(product.price,product.currency),"price"+(hasRegularPrice(product)?" offer":"")));
            if(hasRegularPrice(product))price.append(node("s",this.money(product.regular_price,product.currency),"deal-regular"));
            if(product.unit_price)price.append(node("span",product.unit_price,"small"));
            copy.append(price);
          }
          const footer=node("div",undefined,"deal-card-footer");
          const code=product.article_code||product.ean;
          if(code)footer.append(node("span",code,"deal-article-code"));
          if(productUrl){const open=node("a",/[↗→]$/.test(ui.view)?ui.view:ui.view+" →","deal-open");open.href=productUrl;open.target="_blank";open.rel="noopener noreferrer";footer.append(open)}
          copy.append(footer);item.append(copy);grid.append(item);
        }
        section.append(grid);this.more(section,weekRows.length);results.append(section);
      }
      if(this._nextEffective&&this._sources?.next_week!=="leaflet"&&!this._rows.some(x=>x.scope==="next_week"))
        results.append(node("div",t[15],"deal-empty"));
    };
    draw();
  }
}
class ActionReceiptsCard extends BaseActionCard {
  static getStubConfig(){return {type:"custom:action-receipts-card",page_size:20};}
  constructor(){super();this._details=new Map();this._expanded=new Set();this._qrOverlay=null;this._wakeLock=null;this._qrFullscreen=null;this._previousFilter="";this._brightnessActive=false;this._searchGeneration=0;}
  disconnectedCallback(){this._searchGeneration++;this.closeQr();}
  get receiptUi(){return receiptActionLabels[(this._hass?.language||"en").split("-")[0]]||receiptActionLabels.en}
  get receiptDetailsUi(){return receiptDetailsLabels[(this._hass?.language||"en").split("-")[0]]||receiptDetailsLabels.en}
  load(){this._query="";return this.search()}
  receiptOrderValue(row){
    const date=String(row.purchase_date||"");
    const time=String(row.purchase_time||"");
    if(date&&time)return `${date}T${time}`;
    const encoded=String(row.receipt_id||"").match(/_(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})_/);
    return encoded?`${encoded[1]}-${encoded[2]}-${encoded[3]}T${encoded[4]}:${encoded[5]}:${encoded[6]}`:`${date}T00:00:00`;
  }
  insertReceiptRow(row){
    let low=0,high=this._rows.length;
    const compare=(left,right)=>this.receiptOrderValue(right).localeCompare(this.receiptOrderValue(left))||String(right.receipt_id||"").localeCompare(String(left.receipt_id||""));
    while(low<high){const middle=(low+high)>>>1;if(compare(row,this._rows[middle])<0)high=middle;else low=middle+1;}
    this._rows.splice(low,0,row);
  }
  sortReceiptRows(rows){rows.sort((a,b)=>this.receiptOrderValue(b).localeCompare(this.receiptOrderValue(a))||String(b.receipt_id||"").localeCompare(String(a.receipt_id||"")));}
  async search(){
    const generation=++this._searchGeneration,q=this._query?.trim()||"";
    const isCurrent=()=>generation===this._searchGeneration&&this.isConnected;
    const fold=value=>String(value||"").toLocaleLowerCase().replaceAll("ß","ss");
    const terms=fold(q).split(/\s+/).filter(Boolean);
    this.closeQr();this._loading=false;this._error="";this._rows=[];this._mode=q?"search":"list";
    this._details=new Map();this._expanded=new Set();
    this._scan={query:q,status:"searching",scanned_receipts:0,scanned_items:0,processed_receipts:0,total_receipts:0,failed_receipts:0,searching:true};
    this.render();
    let listed;
    try{listed=await this.service("receipt_list")}
    catch(error){if(!isCurrent())return;this._scan.searching=false;this._error=error.message||String(error);this.render();return}
    if(!isCurrent())return;
    const maximum=Number(this._config.max_receipts)||0;
    const summaries=(listed.receipts||[]).slice(0,maximum>0?maximum:undefined);
    this._scan.total_receipts=summaries.length;
    if(!terms.length){
      this._rows=summaries.map(summary=>({...summary,matched_items:[]}));
      this.sortReceiptRows(this._rows);
      this._scan.processed_receipts=summaries.length;
      this._scan.scanned_receipts=summaries.length;
      this._scan.searching=false;
      this._scan.status=summaries.length?"matches":"no_receipts_returned";
      this.render();
      return;
    }
    const batchSize=2;
    let batchIndex=0,lastPaint=performance.now();
    for(let offset=0;offset<summaries.length;offset+=batchSize){
      if(!isCurrent())return;
      const batch=summaries.slice(offset,offset+batchSize);
      const details=await Promise.all(batch.map(async summary=>{
        try{return {summary,detail:await this.service("receipt_detail",{receipt_id:summary.receipt_id,include_qr:false})}}
        catch(error){return {summary,error}}
      }));
      if(!isCurrent())return;
      for(const {summary,detail,error} of details){
        this._scan.processed_receipts++;
        if(error){this._scan.failed_receipts++;continue}
        const items=detail.items||[];this._scan.scanned_receipts++;this._scan.scanned_items+=items.length;
        const matched=items.filter(item=>terms.every(term=>[item.description,item.article_code,item.ean].some(value=>fold(value).includes(term))));
        if(matched.length){
          this._details.set(summary.receipt_id,{...detail,items});
          this.insertReceiptRow({...summary,...detail,matched_items:matched});
        }
      }
      this._scan.match_count=this._rows.length;
      batchIndex++;
      const lastBatch=offset+batchSize>=summaries.length;
      if(batchIndex%3===0||lastBatch||performance.now()-lastPaint>500){
        this.render();lastPaint=performance.now();
      }
      await new Promise(resolve=>requestAnimationFrame(()=>setTimeout(resolve,0)));
    }
    if(!isCurrent())return;
    this._scan.searching=false;
    this._scan.status=!summaries.length?"no_receipts_returned":!this._scan.scanned_items?"no_items_returned":this._rows.length?"matches":"no_matches";
    this.render();
  }
  detail(row){
    const id=String(row.receipt_id);
    if(this._expanded.has(id)){this._expanded.delete(id);this.closeQr();this.render();return}
    this._expanded.add(id);
    if(!this._detailRequests)this._detailRequests=new Set();
    if(!this._detailLoading)this._detailLoading=new Set();
    if(!this._detailErrors)this._detailErrors=new Map();
    const cached=this._details.get(id);
    if(cached?.barcode_svg){this.render();return}
    if(this._detailRequests.has(id)){this.render();return}
    this._detailRequests.add(id);this._detailLoading.add(id);this._detailErrors.delete(id);this.render();
    return this.service("receipt_detail",{receipt_id:id,include_qr:true}).then(detail=>{
      if(!this.isConnected||!this._expanded.has(id))return;
      const merged={...(this._details.get(id)||{}),...detail,items:detail.items||this._details.get(id)?.items||[]};
      this._details.set(id,merged);
      for(const key of ["purchase_time","store_name","store_street","store_postal_code","store_city","currency","total_amount"]){
        if(detail[key]!==undefined&&detail[key]!==null)row[key]=detail[key];
      }
    }).catch(error=>{
      if(this.isConnected)this._detailErrors.set(id,error.message||String(error));
    }).finally(()=>{
      this._detailRequests.delete(id);this._detailLoading.delete(id);
      if(this.isConnected)this.render();
    });
  }
  closeQr(){
    if(this._wakeLock){const released=this._wakeLock.release?.();released?.catch?.(()=>{});this._wakeLock=null;}
    if(this._qrFullscreen&&document.fullscreenElement===this._qrFullscreen){const exited=document.exitFullscreen?.();exited?.catch?.(()=>{});}
    this._qrFullscreen=null;
    if(this._brightnessActive&&document.documentElement)document.documentElement.style.filter=this._previousFilter;
    this._brightnessActive=false;
    if(this._qrOverlay?.isConnected)this._qrOverlay.remove();
    this._qrOverlay=null;
    this.classList?.remove("modal-open");
    if(this.classList?.contains("modal-host"))this.inert=true;
  }
  popup(title, className="qr-dialog", scanMode=false){
    this.closeQr();
    this.inert=false;
    this.classList?.add("modal-open");
    const overlay=node("div",undefined,"qr-overlay"),dialog=node("div",undefined,className);
    overlay.setAttribute("role","dialog");overlay.setAttribute("aria-modal","true");
    const heading=node("h3",title,"dialog-title"),close=button("×",()=>this.closeQr(),"dialog-close");close.setAttribute("aria-label",this.receiptUi.collapse);
    const headingRow=node("div",undefined,"row dialog-header");headingRow.append(heading,close);dialog.append(headingRow);
    overlay.append(dialog);overlay.addEventListener("click",e=>{if(e.target===overlay)this.closeQr()});
    this.shadowRoot.append(overlay);this._qrOverlay=overlay;this._qrFullscreen=scanMode?dialog:null;
    if(scanMode){
      this._previousFilter=document.documentElement?.style.filter||"";if(document.documentElement){document.documentElement.style.filter="brightness(1.25)";this._brightnessActive=true;}
      const fullscreen=dialog.requestFullscreen?.();fullscreen?.catch?.(()=>{});
      if(navigator.wakeLock?.request)navigator.wakeLock.request("screen").then(lock=>{this._wakeLock=lock}).catch(()=>{});
    }
    close.focus?.();
    return dialog;
  }
  qrElement(detail, className="qr-code"){
    const qr=node("img",undefined,className);qr.alt=this.receiptUi.qr;qr.loading="eager";qr.decoding="sync";qr.src=String(detail.barcode_svg||"");return qr;
  }
  openQr(row){
    const detail=this._details?.get(row.receipt_id)||{},ui=this.receiptUi,dialog=this.popup(ui.qr,"qr-dialog",true);
    dialog.append(node("div",undefined,"qr-brandbar"));
    if(detail.barcode&&detail.barcode_svg){dialog.append(this.qrElement(detail),node("div",String(detail.barcode),"qr-payload"));}
    else dialog.append(node("div",ui.unavailable,"qr-note"));
    const location=[row.store_city||row.store_name,row.purchase_time].filter(Boolean).join(" · ");
    if(location)dialog.append(node("div","📍 "+location,"qr-location"));
  }
  async openOriginal(row){
    const ui=this.receiptUi,dialog=this.popup(ui.originalTitle,"qr-dialog original-dialog receipt-original-dialog",true);
    const header=dialog.querySelector(".dialog-header"),heading=header.querySelector(".dialog-title"),close=header.querySelector(".dialog-close");
    header.classList.add("original-dialog-header");
    const actionUrl=safeLink(row.detail_url);
    const actionLink=node("a","Action App","original-app-link");
    if(actionUrl){actionLink.href=actionUrl;actionLink.target="_blank";actionLink.rel="noopener noreferrer";}
    else actionLink.setAttribute("aria-disabled","true");
    const headerRight=node("div",undefined,"original-header-right");headerRight.append(heading,close);header.replaceChildren(actionLink,headerRight);
    const loading=node("div",ui.originalLoading||"Loading archived receipt…","small");dialog.append(loading);
    try{
      const detail=await this.service("receipt_original",{receipt_id:row.receipt_id});
      if(!dialog.isConnected)return;
      loading.remove();
      const locale=this._hass?.language||"en",language=locale.split("-")[0],copy=originalReceiptLabels[language]||originalReceiptLabels.en;
      const currency=detail.currency||row.currency,dateValue=detail.purchase_date||row.purchase_date;
      const paper=node("article",undefined,"original-paper"),address=detail.store_address||[detail.store_street,
        [detail.store_postal_code,detail.store_city].filter(Boolean).join(" ")].filter(Boolean).join(", ");
      paper.append(actionWordmark());
      const store=node("div",undefined,"original-store");store.append(node("strong",detail.store_name||row.store_name));
      if(address)store.append(node("span",address,"original-address"));
      let longDate="";
      try{longDate=new Intl.DateTimeFormat(locale,{weekday:"long",day:"numeric",month:"long",year:"numeric",timeZone:"UTC"}).format(new Date(dateValue+"T00:00:00Z"))}catch{longDate=this.date(dateValue)}
      const officialDate=detail.date_time_format||"",hasOfficialTime=/\b\d{1,2}:\d{2}\b/.test(officialDate);
      const dateTime=officialDate?(hasOfficialTime||!detail.purchase_time?officialDate:`${officialDate} ${language==="de"?"um ":"at "}${detail.purchase_time}`):
        [longDate,detail.purchase_time?(language==="de"?"um ":"at ")+detail.purchase_time:""].filter(Boolean).join(" ");
      if(dateTime)store.append(node("span",dateTime));
      paper.append(store);
      const items=node("div",undefined,"original-items"),itemHeader=node("div",undefined,"original-line original-table-head");
      itemHeader.append(node("strong",ui.article),node("strong",copy.quantity),node("strong",ui.price));items.append(itemHeader);
      let itemQuantity=0;
      for(const line of detail.items||[]){
        const entry=node("div",undefined,"original-line"),itemCopy=node("div",undefined,"original-item-copy");
        itemCopy.append(node("span",line.description));
        if(line.article_code||line.ean)itemCopy.append(node("span",line.article_code||line.ean,"original-item-code"));
        const quantity=Number(line.quantity??1);if(Number.isFinite(quantity))itemQuantity+=quantity;
        const amount=line.total_price??line.unit_price,price=node("span",line.formatted_total_price||
          (amount===null||amount===undefined?"":this.money(amount,currency)),line.is_offer?"original-offer-price":"");
        entry.append(itemCopy,node("span",String(line.quantity??1),"original-quantity"),price);
        items.append(entry);
      }
      paper.append(items);
      const total=node("div",undefined,"original-total");
      total.append(node("strong",copy.total),node("strong",String(detail.total_quantity??itemQuantity),"original-quantity"),
        node("strong",detail.formatted_total_amount||this.money(detail.total_amount??row.total_amount,currency)));
      paper.append(total);
      const meta=node("section",undefined,"original-meta");
      const paymentLabels=language==="de"?{CASH:"Bargeld",CASH_PAYMENT:"Bargeld",CARD:"Karte",CARD_PAYMENT:"Karte"}:
        {CASH:"Cash",CASH_PAYMENT:"Cash",CARD:"Card",CARD_PAYMENT:"Card"};
      const payment=(detail.payment_methods||[]).map(value=>paymentLabels[String(value).toUpperCase()]||value).join(", ");
      if(payment)meta.append(this.originalMeta(copy.payment,payment));
      if(detail.receipt_number)meta.append(this.originalMeta(copy.receiptNumber,detail.receipt_number));
      if(detail.membership_card_masked)meta.append(this.originalMeta(copy.customerCard,detail.membership_card_masked));
      if(meta.childElementCount)paper.append(meta);
      if(Array.isArray(detail.vat_breakdown)&&detail.vat_breakdown.length){
        const vat=node("div",undefined,"original-vat");
        for(const label of ["%",this.receiptDetailsUi.vat,this.receiptDetailsUi.excluded,this.receiptDetailsUi.included])vat.append(node("strong",label));
        for(const tax of detail.vat_breakdown){
          const rate=String(tax.percentage??"").trim();
          vat.append(node("span",rate?(rate.includes("%")?rate:`${rate}%`):"—"));
          for(const amount of [tax.vat_amount,tax.total_excluding_vat,tax.total_including_vat])vat.append(node("span",amount===null||amount===undefined?"—":this.money(amount,currency)));
        }
        paper.append(vat);
      }
      if(detail.returnable===true&&detail.last_return_date){
        const returnDays=Number.isFinite(Number(detail.return_days))?Number(detail.return_days):"";
        paper.append(node("div",copy.returnAvailable(returnDays,detail.last_return_date),"original-notice"));
      }else if(detail.returnable===false||(detail.return_days_left!==null&&detail.return_days_left!==undefined&&Number(detail.return_days_left)<=0)){
        paper.append(node("div",copy.returnExpired,"original-notice"));
      }
      if(detail.barcode_svg){
        const qr=node("div",undefined,"original-qr");qr.append(node("strong",ui.qrCaption),this.qrElement(detail,"qr-code"));
        if(detail.barcode)qr.append(node("span",String(detail.barcode),"original-qr-payload"));
        paper.append(qr);
      }
      paper.append(node("strong",copy.thanks,"original-thanks"));
      paper.append(node("p",copy.returnShort,"original-footer"));
      if(detail.warranty_years!==null&&detail.warranty_years!==undefined)
        paper.append(node("p",copy.warranty(detail.warranty_years),"original-warranty"));
      dialog.append(paper);
    }catch(error){if(dialog.isConnected)loading.textContent=(ui.originalError||"The archived receipt could not be opened.")+" "+(error.message||String(error));}
  }
  originalMeta(label,value){const row=node("div",undefined,"original-meta-row");row.append(node("span",label),node("strong",value));return row}
  officialWordmark(){return actionWordmark()}
  appendReceiptBreakdown(item,row,detail){
    if(!detail)return;
    const ui=this.receiptDetailsUi,box=node("div",undefined,"receipt-breakdown");let populated=false;
    const addRow=(label,value,className="")=>{
      if(value===null||value===undefined||value==="")return;
      const line=node("div",undefined,"receipt-breakdown-row"+(className?" "+className:""));
      line.append(node("span",label),node("strong",value));box.append(line);populated=true;
    };
    addRow(ui.receiptNumber,detail.receipt_number);
    if(detail.subtotal_amount!==null&&detail.subtotal_amount!==undefined)
      addRow(ui.subtotal,this.money(detail.subtotal_amount,row.currency));
    for(const amount of [detail.employee_discount_amount,detail.other_discount_amount])
      if(amount!==null&&amount!==undefined&&amount!==0)addRow(ui.discount,this.money(amount,row.currency));
    const taxes=Array.isArray(detail.vat_breakdown)?detail.vat_breakdown:[];
    if(taxes.length){
      const table=node("div",undefined,"receipt-tax-grid");
      for(const heading of ["%",ui.vat,ui.excluded,ui.included])table.append(node("strong",heading,"tax-head"));
      for(const tax of taxes){
        table.append(node("span",tax.percentage?String(tax.percentage)+"%":"—","tax-value"));
        table.append(node("span",tax.vat_amount===null||tax.vat_amount===undefined?"—":this.money(tax.vat_amount,row.currency),"tax-value"));
        table.append(node("span",tax.total_excluding_vat===null||tax.total_excluding_vat===undefined?"—":this.money(tax.total_excluding_vat,row.currency),"tax-value"));
        table.append(node("span",tax.total_including_vat===null||tax.total_including_vat===undefined?"—":this.money(tax.total_including_vat,row.currency),"tax-value"));
      }
      box.append(table);populated=true;
    }
    if(detail.payment_methods?.length)addRow(ui.payment,detail.payment_methods.join(", "));
    if(detail.returnable===false)addRow(ui.returnUntil,ui.notReturnable);
    else if(detail.returnable===true){
      const timing=[detail.last_return_date,detail.return_days_left===null||detail.return_days_left===undefined?"":detail.return_days_left+" "+ui.daysLeft].filter(Boolean).join(" · ");
      addRow(ui.returnUntil,timing||detail.return_days);
    }
    if(detail.warranty_years!==null&&detail.warranty_years!==undefined)addRow(ui.warranty,detail.warranty_years);
    addRow(ui.total,this.money(row.total_amount,row.currency),"receipt-grand-total");
    if(populated)item.append(box);
  }
  render(){if(!this._config||!this._hass)return;
    if(this._config.modal_only){this.shadowRoot.replaceChildren(node("style",css));return;}
    const previousInput=this.shadowRoot.activeElement?.type==="search"?this.shadowRoot.activeElement:null;
    const selection=previousInput?{start:previousInput.selectionStart,end:previousInput.selectionEnd}:null;
    const t=this.t,{body,header}=this.frame(this._config.title||CARD_BRAND+" · "+t[5]);header.append(button(t[7],()=>this.load()));
    const toolbar=node("form",undefined,"toolbar"),input=node("input");input.type="search";input.value=this._query||"";input.placeholder=t[6];input.setAttribute("aria-label",t[6]);input.addEventListener("input",()=>{this._query=input.value});
    const submit=node("button",t[8],"primary");submit.type="submit";toolbar.append(input,submit);toolbar.addEventListener("submit",e=>{e.preventDefault();this.search()});
    body.append(toolbar,node("div",t[17],"small"));this.error(body);
    if(this._scan && Number.isInteger(this._scan.scanned_receipts)){
      const de=(this._hass.language||"").startsWith("de"),processed=this._scan.processed_receipts??this._scan.scanned_receipts,total=this._scan.total_receipts??processed;
      body.append(node("div",de
        ? "Durchsucht: "+processed+"/"+total+" Bons · "+this._scan.scanned_items+" Artikelpositionen"+(this._scan.searching?" · Suche läuft …":"")
        : "Scanned: "+processed+"/"+total+" receipts · "+this._scan.scanned_items+" line items"+(this._scan.searching?" · searching …":""),"small"));
      if(this._scan.searching)body.append(node("div",de?"Treffer erscheinen bereits während die übrigen Bons durchsucht werden.":"Matches appear while the remaining receipts are scanned.","receipt-search-progress small"));
      if(this._scan.failed_receipts)body.append(node("div",de
        ? this._scan.failed_receipts+" Bons konnten nicht geladen werden. Die übrigen Treffer bleiben sichtbar."
        : this._scan.failed_receipts+" receipts could not be loaded. Other matches remain visible.","small"));
      if(this._scan.status==="no_receipts_returned"||this._scan.status==="no_items_returned")
        body.append(node("div",de
          ? "Action.com hat keine Bons oder Artikelpositionen geliefert. Prüfe die Anmeldung und deine digitalen Kassenbons."
          : "Action.com returned no receipts or line items. Check your account session and digital receipts.","error"));
    }
    if(this._mode){body.append(node("strong",String(this._rows.length)+" · "+(this._mode==="search"?t[6]:t[7])))}
    const list=node("div",undefined,"records");
    for(const row of this._rows.slice(0,this._limit)){
      const id=String(row.receipt_id),expanded=this._expanded.has(id),detail=this._details.get(id);
      const item=node("div",undefined,"item receipt-item"+(expanded?" receipt-expanded":""));
      const head=node("button",undefined,"receipt-toggle");head.type="button";head.setAttribute("aria-expanded",String(expanded));
      head.addEventListener("click",event=>{event.stopPropagation();this.detail(row)});
      const dateTime=[this.date(row.purchase_date),row.purchase_time].filter(Boolean).join(" ");
      const place=[row.store_postal_code,row.store_city||row.store_name].filter(Boolean).join(" ");
      const street=row.store_street||(row.store_address?String(row.store_address).split(",")[0].trim():"");
      const dateLabel=node("span","📅 "+dateTime,"receipt-date-time"),placeLabel=node("span",place?"• 📍 "+place:"","receipt-meta-place");
      if(place)placeLabel.title=place;
      const addressLabel=node("span",street,"receipt-subtitle");if(street)addressLabel.title=street;
      const total=node("span",undefined,"receipt-total");total.append(node("span",expanded?"⌃":"⌄","receipt-chevron"),node("span",this.money(row.total_amount,row.currency)));
      head.append(dateLabel,placeLabel,total);if(street)head.append(addressLabel);item.append(head);
      item.addEventListener("click",event=>{if(!event.target.closest("button,a,input"))this.detail(row)});
      if(expanded){
        const allLines=detail?.items||row.items||row.matched_items||[];
        const searchTerms=this._mode==="search"?String(this._scan?.query||"").toLocaleLowerCase().replaceAll("ß","ss").split(/\s+/).filter(Boolean):[];
        for(const line of allLines){
          const fields=[line.description,line.article_code,line.ean].map(value=>String(value||"").toLocaleLowerCase().replaceAll("ß","ss"));
          const isSearchMatch=searchTerms.length>0&&searchTerms.every(term=>fields.some(value=>value.includes(term)));
          const entry=node("div",undefined,"receipt-line"+(isSearchMatch?" receipt-search-match":"")),quantity=node("span",`${line.quantity??1}x`,"line-quantity small"),lineCopy=node("div",undefined,"line-copy");
          lineCopy.append(node("div",line.description,"line-title"));
          const code=line.article_code||line.ean;if(code)lineCopy.append(node("div",code,"line-code small"));
          const amount=line.total_price??line.unit_price;
          const price=node("span",amount===null||amount===undefined?"":(line.formatted_total_price||this.money(amount,row.currency)),"line-price small"+(line.is_offer?" receipt-offer-price":""));
          entry.append(quantity,lineCopy,price);item.append(entry);
        }
        if(this._detailLoading?.has(id))item.append(node("div",this._hass.language?.startsWith("de")?"Bon-Details und QR-Code werden geladen …":"Loading receipt details and QR code …","small"));
        if(this._detailErrors?.has(id))item.append(node("div",this._detailErrors.get(id),"error small"));
        if(detail)this.appendReceiptBreakdown(item,row,detail);
        const actions=node("div",undefined,"receipt-document-actions"),spacer=node("span");
        const original=button("🧾 "+this.receiptUi.originalTitle,()=>this.openOriginal(row),"receipt-original-action");
        const qr=button("🔳 "+this.receiptUi.qr,()=>this.openQr(row),"receipt-qr-action");
        qr.disabled=this._detailLoading?.has(id)||!detail;
        actions.append(spacer,original,qr);item.append(actions);
      }
      list.append(item);
    }
    if(this._mode&&!this._rows.length&&!this._scan?.searching)list.append(node("div",t[9],"small"));
    body.append(list);this.more(body,this._rows.length);
    if(previousInput){const replacement=this.shadowRoot.querySelector('input[type="search"]');replacement?.focus({preventScroll:true});if(selection&&replacement?.setSelectionRange)replacement.setSelectionRange(selection.start,selection.end)}
  }
}
if(!customElements.get("action-weekly-deals-card"))customElements.define("action-weekly-deals-card",ActionDealsCard);
if(!customElements.get("action-receipts-card"))customElements.define("action-receipts-card",ActionReceiptsCard);
window.customCards=window.customCards||[];
// The picker uses the browser language before a card receives the HA language.
const pickerLang=(document.documentElement.lang||navigator.language||"en").split("-")[0];
const pickerLabels=labels[pickerLang]||labels.en;
// Former literal English card names are retained as reference:
// ["action-weekly-deals-card","Action.com Non-Food-Discounter Weekly Deals","Current and upcoming offers"]
// ["action-receipts-card","Action.com Non-Food-Discounter Receipts","Private receipt search and details"]
for(const [type,name,description] of [
  ["action-weekly-deals-card",CARD_BRAND+" · "+pickerLabels[0],pickerLabels[1]+" / "+pickerLabels[2]],
  ["action-receipts-card",CARD_BRAND+" · "+pickerLabels[5],pickerLabels[6]+" / "+pickerLabels[12]]
]){
  if(!window.customCards.some(c=>c.type===type))window.customCards.push({type,name,description,preview:true});
}
