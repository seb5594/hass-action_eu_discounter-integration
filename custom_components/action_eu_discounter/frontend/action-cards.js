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
  .item img {width:100%;height:110px;object-fit:contain;border-radius:10px;background:var(--card-background-color)}
  .row {display:flex;gap:10px;justify-content:space-between;align-items:start}
  .receipt-meta {display:flex;gap:6px;align-items:baseline;flex-wrap:wrap}
  .receipt-location {padding-left:2px}
  .receipt-line {display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:start}
  .line-copy {min-width:0}
  .line-title {font-weight:500}
  .line-code {margin-top:2px}
  .line-price {white-space:nowrap;align-self:start}
  .receipt-actions {display:flex;gap:8px;flex-wrap:wrap}
  .qr-overlay {position:fixed;inset:0;z-index:10000;display:grid;place-items:center;padding:20px;
    background:rgba(255,255,255,.97);color:#111;filter:brightness(1.12)}
  .qr-dialog {width:min(92vw,430px);max-height:92vh;overflow:auto;box-sizing:border-box;padding:22px;
    display:grid;gap:14px;justify-items:center;text-align:center;background:#fff;border-radius:22px;
    box-shadow:0 12px 50px rgba(0,0,0,.35)}
  .qr-dialog h3 {margin:0;font-size:1.25rem}
  .qr-code {display:block;width:min(78vw,320px);min-height:180px;background:#fff;padding:8px}
  .qr-payload {max-width:100%;word-break:break-all;font-size:.75rem;color:#444}
  .qr-note {font-size:.82rem;color:#555}
  .original-dialog {width:min(96vw,760px);height:min(94vh,960px);max-height:94vh;overflow:hidden;padding:10px}
  .original-frame {display:block;width:100%;height:100%;min-height:0;border:0;border-radius:12px;background:#fff}
  .original-action {display:block}
  .original-action button {width:100%;border-radius:14px}
  .small {font-size:.84rem;color:var(--secondary-text-color)}
  a {color:var(--primary-color);text-decoration:none}
  .error {color:var(--error-color);white-space:pre-wrap}
  .price {font-size:1.2rem;font-weight:700;white-space:nowrap}
  .period {padding:9px 12px;border-radius:15px;background:var(--secondary-background-color)}
  .footer {display:flex;justify-content:center}
`;
const node = (tag, text, cls) => { const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e; };
const button = (title, fn, cls) => {const b=node("button",title,cls);b.type="button";b.addEventListener("click",fn);return b;};
function safeLink(url) {try {const u=new URL(url);return u.protocol==="https:" && (u.hostname==="www.action.com" || u.hostname.endsWith(".publications.action.com")) ? u.href:null;}catch{return null;}}
const receiptActionLabels = {
  en: {collapse:"Collapse", qr:"🔳 QR code", original:"Show original receipt", originalTitle:"Original receipt", originalLoading:"Loading the Action.com receipt…", originalError:"The original Action.com receipt could not be loaded. Check the account session and try again.", unavailable:"No QR code was supplied for this receipt."},
  de: {collapse:"Einklappen", qr:"🔳 QR-Code", original:"Original Bon anzeigen", originalTitle:"Original Bon", originalLoading:"Action.com-Originalbon wird geladen…", originalError:"Der Originalbon von Action.com konnte nicht geladen werden. Prüfe die Kontoanmeldung und versuche es erneut.", unavailable:"Für diesen Bon wurde kein QR-Code geliefert."},
  cs: {collapse:"Sbalit", qr:"🔳 QR kód", original:"Zobrazit originální doklad", originalTitle:"Originální doklad", unavailable:"Pro tento doklad nebyl dodán QR kód."},
  es: {collapse:"Contraer", qr:"🔳 Código QR", original:"Mostrar recibo original", originalTitle:"Recibo original", unavailable:"Este recibo no contiene un código QR."},
  fr: {collapse:"Réduire", qr:"🔳 Code QR", original:"Afficher le ticket original", originalTitle:"Ticket original", unavailable:"Aucun code QR n’a été fourni pour ce ticket."},
  it: {collapse:"Comprimi", qr:"🔳 Codice QR", original:"Mostra scontrino originale", originalTitle:"Scontrino originale", unavailable:"Per questo scontrino non è disponibile alcun codice QR."},
  nl: {collapse:"Inklappen", qr:"🔳 QR-code", original:"Originele kassabon tonen", originalTitle:"Originele kassabon", unavailable:"Voor deze kassabon is geen QR-code geleverd."},
  pl: {collapse:"Zwiń", qr:"🔳 Kod QR", original:"Pokaż oryginalny paragon", originalTitle:"Oryginalny paragon", unavailable:"Dla tego paragonu nie otrzymano kodu QR."},
  pt: {collapse:"Recolher", qr:"🔳 Código QR", original:"Mostrar recibo original", originalTitle:"Recibo original", unavailable:"Este recibo não forneceu um código QR."},
  ro: {collapse:"Restrânge", qr:"🔳 Cod QR", original:"Afișează bonul original", originalTitle:"Bon original", unavailable:"Pentru acest bon nu a fost furnizat niciun cod QR."},
  sk: {collapse:"Zbaliť", qr:"🔳 QR kód", original:"Zobraziť originálny doklad", originalTitle:"Originálny doklad", unavailable:"Pre tento doklad nebol dodaný QR kód."},
  hr: {collapse:"Sažmi", qr:"🔳 QR kod", original:"Prikaži izvorni račun", originalTitle:"Izvorni račun", unavailable:"Za ovaj račun nije dostavljen QR kod."},
  sl: {collapse:"Strni", qr:"🔳 Koda QR", original:"Prikaži izvirni račun", originalTitle:"Izvirni račun", unavailable:"Za ta račun QR-koda ni bilo."},
  bg: {collapse:"Свиване", qr:"🔳 QR код", original:"Покажи оригиналната бележка", originalTitle:"Оригинална бележка", unavailable:"За тази бележка няма предоставен QR код."},
};
class BaseActionCard extends HTMLElement {
  constructor(){super();this.attachShadow({mode:"open"});this._rows=[];this._limit=30;this._loading=false;this._error="";}
  get t(){return labels[(this._hass?.language||"en").split("-")[0]]||labels.en}
  set hass(h){this._hass=h;if(!this._ready&&this._config){this._ready=true;this.render();}}
  setConfig(config){this._config={...config};this._limit=Math.max(1,Number(config.page_size)||30);if(this._hass){this._ready=true;this.render();}}
  getCardSize(){return 5;}
  async service(name,data={}) {
    if(!this._hass)throw Error("Home Assistant unavailable");
    const response=await this._hass.callWS({type:"call_service",domain:DOMAIN,service:name,return_response:true,
      service_data:{...data,...(this._config.entry_id?{entry_id:this._config.entry_id}:{})}});
    return response.response ?? response;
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
  setConfig(c){this._current=c.current!==false;this._next=c.next!==false;this._layout=c.layout||"grid";super.setConfig(c)}
  set hass(h){super.hass=h;if(this._ready&&!this._started){this._started=true;this.load()}}
  load(){return this.run(async()=>{const r=await this.service("weekly_deals_list");this._rows=r.items||[];this._periods=r.periods||{};this._sources=r.sources||{};this._counts=r.offer_counts_by_week||{};this._authed=!!r.is_authenticated})}
  // Upcoming week offers live behind the authenticated account; keep the chip
  // visible but inert when the user is not signed in.
  get _nextEffective(){return this._next&&this._authed}
  render(){if(!this._config||!this._hass)return;const t=this.t,{body,header}=this.frame(this._config.title||CARD_BRAND+" · "+t[0]);header.append(button(t[4],()=>this.load()));
    const toolbar=node("div",undefined,"toolbar");
    const chip=(text,active,fn)=>{const b=button(text,fn,"chip"+(active?" active":""));b.setAttribute("aria-pressed",String(active));return b};
    const nextLabel=this._authed?t[2]:(t[2]+" 🔒");
    toolbar.append(chip(t[1],this._current,()=>{this._current=!this._current;this.render()}),chip(nextLabel,this._nextEffective,()=>{if(!this._authed)return;this._next=!this._next;this.render()}),
      chip(this._layout==="grid"?t[13]:t[14],false,()=>{this._layout=this._layout==="grid"?"list":"grid";this.render()}));
    body.append(toolbar);const input=node("input");input.type="search";input.placeholder=t[3];input.value=this._query||"";input.addEventListener("input",()=>{this._query=input.value;draw()});body.append(input);
    for(const key of ["current","next"]){if((key==="current"&&!this._current)||(key==="next"&&!this._nextEffective))continue;const p=this._periods?.[key];if(p){const line=node("div",undefined,"period");const scope=key==="current"?"current_week":"next_week";const count=this._counts?.[scope]??this._rows.filter(x=>x.scope===scope).length;line.append(node("strong",(key==="current"?t[1]:t[2])+" ("+count+")"),node("div",p.label||this.date(p.valid_from)+" – "+this.date(p.valid_to),"small"));const url=safeLink(p.leaflet_url);if(url){const a=node("a",t[12]);a.href=url;a.target="_blank";a.rel="noopener noreferrer";line.append(a)}body.append(line)}}
    this.error(body);if(this._nextEffective&&this._sources&&this._sources.next_week!=="leaflet"&&!this._rows.some(x=>x.scope==="next_week"))body.append(node("div",t[15],"small"));
    if(this._next&&!this._authed)body.append(node("div",(t[18]||"Sign in to see upcoming offers."),"small"));
    const results=node("div");body.append(results);const draw=()=>{results.replaceChildren();const q=(this._query||"").toLocaleLowerCase();const rows=this._rows.filter(x=>(x.scope==="current_week"?this._current:x.scope==="next_week"?this._nextEffective:false)&&[x.title,x.article_code,x.ean].some(v=>String(v||"").toLocaleLowerCase().includes(q)));
      const grid=node("div",undefined,"records"+(this._layout==="grid"?" grid":""));for(const x of rows.slice(0,this._limit)){const item=node("div",undefined,"item");if(this._config.show_images!==false&&x.image_url){try{const url=new URL(x.image_url);if(url.protocol==="https:"){const img=node("img");img.src=url.href;img.loading="lazy";img.alt="";item.append(img)}}catch{}}
        const a=safeLink(x.url);if(a){const link=node("a",x.title);link.href=a;link.target="_blank";link.rel="noopener noreferrer";item.append(link)}else item.append(node("strong",x.title));item.append(node("div",x.scope==="current_week"?t[1]:t[2],"small"));if(x.article_code)item.append(node("div","#"+x.article_code,"small"));if(x.price!==null&&x.price!==undefined)item.append(node("div",this.money(x.price,x.currency),"price"));grid.append(item)}
      if(!rows.length&&!this._loading)grid.append(node("div",t[9],"small"));results.append(grid);this.more(results,rows.length)};draw();
  }
}
class ActionReceiptsCard extends BaseActionCard {
  static getStubConfig(){return {type:"custom:action-receipts-card",page_size:20};}
  constructor(){super();this._details=new Map();this._expanded=new Set();this._qrOverlay=null;this._wakeLock=null;this._qrFullscreen=null;this._previousFilter="";this._brightnessActive=false;}
  disconnectedCallback(){this.closeQr();}
  get receiptUi(){return receiptActionLabels[(this._hass?.language||"en").split("-")[0]]||receiptActionLabels.en}
  load(){this._query="";return this.search()}
  // Blank queries previously returned early; allow browsing all receipts.
  // search(){const q=this._query?.trim();if(!q)return;...}
  search(){const q=this._query?.trim()||"";return this.run(async()=>{
    this.closeQr();this._rows=[];this._mode=q?"search":"list";this._details=new Map();this._expanded=new Set();
    this._scan={query:q,status:"searching",scanned_receipts:0,scanned_items:0,processed_receipts:0,total_receipts:0,failed_receipts:0,searching:true};this.render();
    let listed;
    try{listed=await this.service("receipt_list")}catch(error){this._scan.searching=false;throw error}
    const maximum=Number(this._config.max_receipts)||0;
    const fold=value=>String(value||"").toLocaleLowerCase().replaceAll("ß","ss"),summaries=(listed.receipts||[]).slice(0,maximum>0?maximum:undefined),terms=fold(q).trim().split(/\s+/).filter(Boolean);
    this._scan.total_receipts=summaries.length;
    if(!terms.length)this._rows=summaries.map(summary=>({...summary,matched_items:[]}));
    this.render();
    for(let offset=0;offset<summaries.length;offset+=3){
      const batch=summaries.slice(offset,offset+3);
      const details=await Promise.all(batch.map(async summary=>{
        try{return {summary,detail:await this.service("receipt_detail",{receipt_id:summary.receipt_id,include_qr:false})}}
        catch(error){return {summary,error}}
      }));
      for(const {summary,detail,error} of details){
        this._scan.processed_receipts++;
        if(error){this._scan.failed_receipts++;continue}
        const items=detail.items||[];this._scan.scanned_receipts++;this._scan.scanned_items+=items.length;
        const matched=items.filter(item=>terms.every(term=>[item.description,item.article_code,item.ean].some(value=>fold(value).includes(term))));
        if(terms.length&&matched.length)this._rows.push({...summary,...detail,matched_items:matched});
        else if(!terms.length){
          const row=this._rows.find(item=>item.receipt_id===summary.receipt_id);
          if(row){row.matched_items=items;for(const key of ["purchase_time","store_name","store_street","store_postal_code","store_city","currency","total_amount"])if(detail[key]!==undefined&&detail[key]!==null)row[key]=detail[key]}
        }
      }
      this._rows.sort((a,b)=>String(b.purchase_date||"").localeCompare(String(a.purchase_date||"")));
      this._scan.match_count=this._rows.length;this.render();
      await new Promise(resolve=>requestAnimationFrame(()=>resolve()));
    }
    this._scan.searching=false;
    this._scan.status=!summaries.length?"no_receipts_returned":!this._scan.scanned_items?"no_items_returned":this._rows.length?"matches":"no_matches";
  })}
  detail(row){if(this._expanded?.has(row.receipt_id)){this._expanded.delete(row.receipt_id);this.closeQr();this.render();return}return this.run(async()=>{const r=await this.service("receipt_detail",{receipt_id:row.receipt_id,include_qr:true});if(!this._details)this._details=new Map();if(!this._expanded)this._expanded=new Set();this._details.set(row.receipt_id,{...r,items:r.items||[]});for(const key of ["purchase_time","store_name","store_street","store_postal_code","store_city","currency","total_amount"]){if(r[key]!==undefined&&r[key]!==null)row[key]=r[key];}this._expanded.add(row.receipt_id)})}
  closeQr(){
    if(this._wakeLock){const released=this._wakeLock.release?.();released?.catch?.(()=>{});this._wakeLock=null;}
    if(this._qrFullscreen&&document.fullscreenElement===this._qrFullscreen){const exited=document.exitFullscreen?.();exited?.catch?.(()=>{});}
    this._qrFullscreen=null;
    if(this._brightnessActive&&document.documentElement)document.documentElement.style.filter=this._previousFilter;
    this._brightnessActive=false;
    if(this._qrOverlay?.isConnected)this._qrOverlay.remove();
    this._qrOverlay=null;
  }
  popup(title, className="qr-dialog"){
    this.closeQr();
    const overlay=node("div",undefined,"qr-overlay"),dialog=node("div",undefined,className);
    overlay.setAttribute("role","dialog");overlay.setAttribute("aria-modal","true");
    const heading=node("h3",title),close=button("×",()=>this.closeQr());close.setAttribute("aria-label",this.receiptUi.collapse);
    const headingRow=node("div",undefined,"row");headingRow.style.width="100%";headingRow.append(heading,close);dialog.append(headingRow);
    overlay.append(dialog);overlay.addEventListener("click",e=>{if(e.target===overlay)this.closeQr()});
    this.shadowRoot.append(overlay);this._qrOverlay=overlay;this._qrFullscreen=dialog;
    this._previousFilter=document.documentElement?.style.filter||"";if(document.documentElement){document.documentElement.style.filter="brightness(1.25)";this._brightnessActive=true;}
    const fullscreen=dialog.requestFullscreen?.();fullscreen?.catch?.(()=>{});
    if(navigator.wakeLock?.request)navigator.wakeLock.request("screen").then(lock=>{this._wakeLock=lock}).catch(()=>{});
    close.focus?.();
    return dialog;
  }
  qrElement(detail, className="qr-code"){
    const qr=node("img",undefined,className);qr.alt=this.receiptUi.qr;qr.loading="eager";qr.decoding="sync";qr.src=String(detail.barcode_svg||"");return qr;
  }
  openQr(row){
    const detail=this._details?.get(row.receipt_id)||{},ui=this.receiptUi,dialog=this.popup(ui.qr);
    if(detail.barcode&&detail.barcode_svg){dialog.append(this.qrElement(detail),node("div","Payload: "+String(detail.barcode),"qr-payload"));}
    else dialog.append(node("div",ui.unavailable,"qr-note"));
    dialog.append(node("div",(row.store_name||"")+((row.purchase_time)?" · "+row.purchase_time:""),"small"));
  }
  async openOriginal(row){
    const ui=this.receiptUi,dialog=this.popup(ui.originalTitle,"qr-dialog original-dialog"),loading=node("div",ui.originalLoading||"Loading the Action.com receipt…","small");dialog.append(loading);
    try{
      const result=await this.service("receipt_original",{receipt_id:row.receipt_id});
      if(!dialog.isConnected)return;
      if(typeof result.html!=="string"||!result.html.includes("<html"))throw Error("Invalid receipt page response");
      const frame=node("iframe",undefined,"original-frame");frame.title=ui.originalTitle;frame.referrerPolicy="no-referrer";frame.setAttribute("sandbox","");frame.srcdoc=result.html;
      loading.remove();dialog.append(frame);
    }catch(error){if(dialog.isConnected)loading.textContent=(ui.originalError||"The original Action.com receipt could not be loaded.")+" "+(error.message||String(error));}
  }
  render(){if(!this._config||!this._hass)return;const t=this.t,{body,header}=this.frame(this._config.title||CARD_BRAND+" · "+t[5]);header.append(button(t[7],()=>this.load()));const toolbar=node("form",undefined,"toolbar");const input=node("input");input.type="search";input.value=this._query||"";input.placeholder=t[6];input.setAttribute("aria-label",t[6]);input.disabled=this._loading;input.addEventListener("input",()=>{this._query=input.value});const submit=node("button",t[8],"primary");submit.type="submit";submit.disabled=this._loading;toolbar.append(input,submit);toolbar.addEventListener("submit",e=>{e.preventDefault();this.search()});body.append(toolbar,node("div",t[17],"small"));this.error(body);
    if(this._scan && Number.isInteger(this._scan.scanned_receipts)){
      const de=(this._hass.language||"").startsWith("de"),processed=this._scan.processed_receipts??this._scan.scanned_receipts,total=this._scan.total_receipts??processed;
      body.append(node("div",de
        ? "Durchsucht: "+processed+"/"+total+" Bons · "+this._scan.scanned_items+" Artikelpositionen"+(this._scan.searching?" · Suche läuft …":"")
        : "Scanned: "+processed+"/"+total+" receipts · "+this._scan.scanned_items+" line items"+(this._scan.searching?" · searching …":""),"small"));
      if(this._scan.failed_receipts)body.append(node("div",de
        ? this._scan.failed_receipts+" Bons konnten nicht geladen werden. Die übrigen Treffer bleiben sichtbar."
        : this._scan.failed_receipts+" receipts could not be loaded. Other matches remain visible.","small"));
      if(this._scan.status==="no_receipts_returned"||this._scan.status==="no_items_returned")
        body.append(node("div",de
          ? "Action.com hat keine Bons oder Artikelpositionen geliefert. Prüfe die Anmeldung und deine digitalen Kassenbons."
          : "Action.com returned no receipts or line items. Check your account session and digital receipts.","error"));
    }
    if(this._mode){body.append(node("strong",String(this._rows.length)+" · "+(this._mode==="search"?t[6]:t[7])))}
    const collapseLabel=this.receiptUi.collapse;
    const list=node("div",undefined,"records");for(const row of this._rows.slice(0,this._limit)){const item=node("div",undefined,"item"),head=node("div",undefined,"row"),left=node("div"),meta=node("div",undefined,"receipt-meta");
      meta.append(node("strong",this.date(row.purchase_date)),node("span","•","small"),node("span",row.store_name,"small"));left.append(meta);head.append(left,node("div",this.money(row.total_amount,row.currency),"price"));item.append(head);
      const address=[row.store_street,[row.store_postal_code,row.store_city].filter(Boolean).join(" ")].filter(Boolean).join(", ");
      const location=[address,row.purchase_time].filter(Boolean).join(" · ");if(location)item.append(node("div",location,"receipt-location small"));
      const expanded=this._expanded?.has(row.receipt_id);const detail=this._details?.get(row.receipt_id);const allLines=detail?.items||row.matched_items||[];const lines=expanded?allLines:allLines.slice(0,3);
      if(expanded){const originalAction=node("div",undefined,"original-action");originalAction.append(button(this.receiptUi.original,()=>this.openOriginal(row)));item.append(originalAction)}
      for(const line of lines){const r=node("div",undefined,"receipt-line"),copy=node("div",undefined,"line-copy"),title=node("div",undefined,"line-title");title.textContent=[(line.quantity??1)+"x",line.description].filter(Boolean).join(" ");copy.append(title);const code=line.article_code||line.ean;if(code)copy.append(node("div",code,"line-code small"));const amount=line.unit_price??line.total_price;r.append(copy,node("span",amount===null||amount===undefined?"":this.money(amount,row.currency),"line-price small"));item.append(r)}
      const actions=node("div",undefined,"receipt-actions");actions.append(button(expanded?collapseLabel:t[12],()=>this.detail(row)));if(expanded)actions.append(button(this.receiptUi.qr,()=>this.openQr(row)));item.append(actions);list.append(item)}
    if(this._mode&&!this._rows.length&&!this._loading)list.append(node("div",t[9],"small"));body.append(list);this.more(body,this._rows.length)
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
