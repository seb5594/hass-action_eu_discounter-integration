<div align="center">

<img src="custom_components/action_eu_discounter/brand/logo.png" alt="Action.com" width="320" />

# Action.com (European Non-Food-Discounter) für Home Assistant

🇩🇪 Deutsch · [🇬🇧 English](README.md)

[![HACS · Marketplace](https://img.shields.io/badge/HACS-Marketplace-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&repository=hass-action_eu_discounter-integration&category=integration)
[![Mindest-Home-Assistant](https://img.shields.io/badge/HA-%E2%89%A5%202023.12-03a9f4?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![action.com API](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/api_status_badge.json)](.github/api_status.json)
[![Tests](https://img.shields.io/badge/tests-200%20bestanden-157F71)](tests/)
[![Lizenz MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Buy me a Beer](https://img.shields.io/badge/Support-Buy%20me%20a%20B̶e̶e̶r̶-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/seb5594)
[![PayPal](https://img.shields.io/badge/Support-PayPal-0070BA?logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=QMQPNRENXDN26)

</div>

> **⚠️ Hinweis / Inoffizielles Projekt.** Diese Integration steht in **keiner**
> Verbindung zu Action.com, wird von Action.com weder unterstützt noch autorisiert. Alle Marken,
> Logos und Namen von Action.com verbleiben beim jeweiligen Rechteinhaber. Die vollständige
> rechtliche Erklärung findest du in [`DISCLAIMER.md`](DISCLAIMER.md).

---

🛒 **Europas liebsten Non-Food-Discounter in Home Assistant holen.** Diese Integration
verwandelt den öffentlichen Katalog von [action.com](https://www.action.com/) in echte
HA-Entitäten: Wochenangebote, Neuheiten, saisonale „Momente", Produktrückrufe, die
nächstgelegenen Filialen auf deiner Karte — und **personalisierte Alarme** für dich,
deine Partnerin, deine Eltern oder wen auch immer du informieren möchtest.

<p align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/sidebar-offers-desktop.png" alt="Action.com-Seitenleiste mit den Angeboten der Woche" width="600">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/sidebar-new-arrivals-phone-dark.png" alt="Neuheiten auf dem Handy mit dunklem Theme" width="186">
</p>

## ✨ Highlights

- 🌍 **20 europäische Märkte** automatisch erkannt aus deiner `zone.home`, dem HA-Land
  und der Zeitzone (`de-de`, `de-at`, `de-ch`, `nl-nl`, `nl-be`, `fr-fr`, `fr-be`,
  `fr-ch`, `fr-lu`, `es-es`, `pt-pt`, `it-it`, `it-ch`, `pl-pl`, `cz-cs`, `sk-sk`,
  `hr-hr`, `sl-si`, `ro-ro`, `bg-bg`).
- 🗺️ **Filialen auf der Karte** — Action.com veröffentlicht sein komplettes europäisches
  Netz von ~3 700 Filialen als ein einziger Koordinaten-Datensatz; wir wählen die
  nächstgelegenen rund um dein Zuhause per Haversine-Formel, mit Ein-Klick-Google-Maps-
  Routenlink.
- 🏷️ **Wochenangebote, 🆕 Neuheiten, 🎄 Momente, ⚠️ Produktrückrufe** — alles
  sprach-agnostisch, funktioniert in jedem Markt ohne hartkodierte deutsche Slugs.
- 💶 **Vollständige Listen mit Preisen:** alle Seiten der Angebots- und Neuheitenliste,
  jedes Produkt mit Foto, Kurzbeschreibung, Preis, Grundpreis und bei Angeboten mit
  regulärem Preis und Ersparnis. Angebote, die nur im Prospekt stehen, werden mit einer
  einzigen Shop-Suche ergänzt.
- 👨‍👩‍👧 **Multi-Profil-Alarme:** nur **ein** Action.com-Konto pro Config-Entry, aber
  **beliebig viele Alarm-Profile** (eins pro Person). Jedes Profil hat seinen eigenen
  Spitznamen, optionale `person`-Bindung, eigene Stichworte und Kategorie-Watchlist —
  und einen eigenen **individuellen Benachrichtigungskanal**: jeder HA-Service mit
  Jinja-Templates (`{{ title }}` / `{{ message }}`). Perfekt, um deiner Partnerin, einem
  Elternteil oder einer Familien-Gruppe eine Nachricht zu schicken, sobald etwas
  Interessantes auftaucht.
- 🧾 **Bonsuche** für eingeloggte Kunden: Finde das Kaufdatum eines Artikels per
  Stichwort / Artikelnummer / EAN — unbezahlbar für Umtausch & Garantie.
- ❤️ **API-Health-Badge** — ein wöchentlicher GitHub-Actions-Workflow führt unsere
  Parser gegen die Live-Seite aus; das [action.com API](#)-Badge oben zeigt das Datum
  des letzten grünen Laufs. Ändert Action.com sein Markup, siehst du (und ich) das sofort.


Filialdetails: Falls Action.com keine eindeutige Filial-URL liefert, werden ausschließlich öffentliche Filialkoordinaten (nicht die Home-Zone) zur einmaligen, zwischengespeicherten Abfrage bei Overpass verwendet. Adressen und Öffnungszeiten können aus [OpenStreetMap](https://www.openstreetmap.org/copyright) stammen; fehlende Daten werden nicht erfunden. Daten © OpenStreetMap-Mitwirkende.

## 📦 Installation

### Home Assistant Marketplace (ab 2026.11)

1. Öffne **Einstellungen → Marketplace → Über Link hinzufügen** und gib
   `https://github.com/seb5594/hass-action_eu_discounter-integration` ein.
   Verbinde GitHub, wenn Home Assistant danach fragt. Wähle bei Bedarf **Integration**.
2. Öffne **Action.com (European Non-Food-Discounter)** im Marketplace und wähle **Installieren**
   oder **Aktualisieren**. Der Marketplace lädt das Release-Archiv selbst herunter.
3. Starte Home Assistant neu, wenn er dazu auffordert. Füge bei einer Erstinstallation
   **Action.com (European Non-Food-Discounter)** unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** hinzu.

Die Integration unterstützt Home Assistant Core ab 2023.12.0 und damit die Core-Versionen der letzten drei Jahre. Auf älteren Home-Assistant-Versionen mit HACS kannst du dieselbe URL unter
**HACS → Benutzerdefinierte Repositorys** mit der Kategorie **Integration** hinzufügen.

### Manuell

Lade `action_eu_discounter.zip` von der [Release-Seite](https://github.com/seb5594/hass-action_eu_discounter-integration/releases/latest).
Entpacke den Inhalt in `config/custom_components/action_eu_discounter/`, sodass
`manifest.json` direkt in diesem Ordner liegt. Starte Home Assistant neu.

## 🔐 Zwei Wege, sich bei Action.com anzumelden

Jeder Pfad verifiziert die Session über die Action.com-Kassenbon-API, bevor sie gespeichert
wird. Zugangsdaten und erneuerte Session-Cookies liegen für die automatische Anmeldung
nach Core-Neustarts im privaten Integrationsspeicher von Home Assistant. Sie stehen nicht
im Konfigurationseintrag oder dessen Optionen; eine Cookie-Erneuerung löst deshalb keinen
erneuten Setup-Ladevorgang aus. Session-Cookies werden über den offiziellen
Action.com-Refresh-Endpunkt erneuert, wenn sie ein Refresh-Token enthalten.

| Weg | Am besten für | Was er nutzt |
| --- | --- | --- |
| 🔐 **Direkt anmelden** *(Standard)* | Jede Installation — Core, Container, Supervisor und HA Companion App | HTTPS-POST an `/api/auth/login`; Zugangsdaten bleiben im privaten HA-Speicher für automatische Anmeldung. |
| 🍪 **Session-Cookie** *(Experten)* | Skripte / headless Workflows | Füge ein selbst erfasstes Cookie ein. |

## 🚀 Schnellstart

Die geführte Einrichtung dauert unter einer Minute:

1. **🛒 Storefront wählen.** Vorausgewählt aus deiner HA-`zone.home`, Land und Zeitzone
   — nur ändern, wenn die Vorauswahl nicht stimmt.
2. **🔐 Kontowahl.** Du kannst den Login komplett überspringen — **alle öffentlichen
   Funktionen** (Filialkarte, Angebote, Neuheiten, Rückrufe, Profil-Alarme)
   funktionieren **ohne** Action.com-Konto. Nur Bonsuche und Favoriten brauchen eins.
3. **🔑 Anmeldung (optional).** Wähle **Direkt anmelden** oder **Session-Cookie**. [Anmeldung einrichten](#auf-actioncom-anmelden).
4. **📍 Filialsuche.** Suchradius (Standard 25 km) und Anzahl der Filialen festlegen.
5. **👤 Profile.** Pro Person ein Profil anlegen (siehe unten).

## 👨‍👩‍👧 Multi-Profil-Alarme

Ein Profil ist jede Person, für die du benachrichtigt werden willst. Du kannst beliebig
viele haben, und **ein Profil braucht keine Home-Assistant-Person-Entität** — ein
Spitzname reicht (ideal für Familienmitglieder oder Freunde ohne HA).

Jedes Profil hat:

| Feld | Zweck |
| --- | --- |
| ✨ **Spitzname** | Bezeichnung in Sensor-Namen („Partnerin", „Alex", „Mama"…) |
| 🏠 **HA-Person** *(optional)* | Bindung an eine bestehende `person.*`-Entität |
| 🔎 **Stichworte** | Jeder Suchbegriff wird als eigener Chip gespeichert und ohne Beachtung der Groß-/Kleinschreibung mit Titel / Marke / Beschreibung / Code / EAN abgeglichen |
| 🗂️ **Kategorien** | Config Flow und Action.com-Seitenleisten-Panel zeigen einen ein- und ausklappbaren, scrollbar begrenzten Baum. Die Auswahl der Hauptkategorie aktiviert alle Unterkategorien; sie können danach einzeln geändert werden. |
| 🆕 **Neuheiten beobachten** / 🏷️ **Wochenangebote beobachten** | Pro Quelle schaltbar |
| 📅 **Angebotszeitraum** | Wähle im Produktalarm die aktuelle Woche, die nächste oder beide. Im Panel unter **Angebote** wechselst du zwischen den Wochen. Die Zähler berücksichtigen Profil, Suche und Kategorie. |
| 📣 **Benachrichtigungs-Service** *(optional)* | JEDER Home-Assistant-Service: `notify.mobile_app_alex`, `script.benachrichtige_partnerin`, `telegram_bot.send_message`, `notify.familien_gruppe`, … |
| ⚙️ **Benachrichtigungs-Daten** *(optional)* | Felder werden vor dem Ausführen der Aktion mit HA-Jinja gerendert. Verfügbar: `{{ title }}`, `{{ message }}`, `{{ markdown }}`, `{{ matches }}` |

### 📨 Template-Variablen im Benachrichtigungskanal

Die Integration rendert die Matches einmal und stellt das Ergebnis als Variablen für
dein YAML-Daten-Template bereit:

| Variable | Form | Verwenden wenn |
| --- | --- | --- |
| `{{ title }}` | reiner String | jeder Kanal (Überschrift / Push-Titel) |
| `{{ message }}` | mehrzeiliger Klartext, **eine Zeile pro Match mit angehängter action.com-URL** (`• Smarte Deckenleuchte [3226886] (new) — https://www.action.com/de-de/p/3226886/…`) | SMS, Push, E-Mail, generische Notify-Services |
| `{{ markdown }}` | dieselbe Liste als `[Titel](url)` Inline-Links | Telegram, Discord, Matrix, Slack |
| `{{ matches }}` | Liste von Dicts (`title`, `url`, `article_code`, `kind`, `android_intent_url`) | eigene Jinja-Layouts |
| `{{ match_count }}` | Ganzzahl | Schwellen, Logik |

Jede Produkt-URL ist ein normaler `https://www.action.com/{hreflang}/p/{code}/{slug}/`-Link.
Das **ist** bereits ein Smart-Link: Action.com veröffentlicht ein [Android-App-Links-Manifest](https://www.action.com/.well-known/assetlinks.json)
(Paket `com.action.consumerapp`) sowie ein [iOS-Universal-Links-Manifest](https://www.action.com/.well-known/apple-app-site-association),
daher öffnet dieselbe URL auf **Smartphones direkt die Action.com-App (falls installiert)**
und sonst **den Browser** — kein Custom-Scheme nötig. Für den seltenen Fall, dass eine
Android-Messenger-App den Link kapert und nicht weiterreicht, enthält jedes Match
zusätzlich einen expliziten `android_intent_url`-Fallback.

### 💡 Beispiel: Partnerin über Stich / Grinch / Lern-Produkte benachrichtigen

Profil-Felder:

- **Spitzname:** `Partnerin`
- **Stichworte:** `Stich, Grinch, Lern`
- **Kategorien:** `spielzeug, hobby`
- **Benachrichtigungs-Service:** `script.benachrichtige_partnerin`
- **Benachrichtigungs-Daten-Template:**

  ```yaml
  title: "Neue Action.com-Treffer für dich 💙 ({{ match_count }})"
  message: "{{ message }}"
  data:
    tag: action-partnerin
    priority: high
    # Telegram / Discord / Matrix: stattdessen die Markdown-Variante, dann sind die Titel klickbar.
    # message: "{{ markdown }}"
  ```

Das war's. Sobald ein passendes Produkt im Katalog-Zyklus erscheint, feuert die
Integration `script.benachrichtige_partnerin` mit dem gerenderten Titel, dem
Match-Digest als `message` (jede Produktzeile ist auf dem Empfänger-Smartphone
klickbar und öffnet die Action.com-App) und allem, was du unter `data:` ergänzt hast.
Kombiniert mit der mitgelieferten Automation-Blueprint
([`blueprints/automation/action_notify_profile.yaml`](blueprints/automation/action_notify_profile.yaml))
wird eine Nachricht nur bei *neuen* Matches ausgelöst.

Auch benutzerdefinierte Aktionen rendern verschachtelte Jinja-Ausdrücke vor dem Aufruf. Ein Notify-Service, der `title` und `message` erwartet, kann beispielsweise diese Werte erhalten, statt die Vorlagen als Klartext zu senden:

```yaml
title: "*{{ title }}*"
message: "{{ message }}"
```

## 📡 Entitäten & Dienste

Pro Config-Entry bekommst du:

- `sensor.action_weekly_deals` · `sensor.action_new_arrivals` · `sensor.action_product_recalls`
- `sensor.action_nearest_store` (Distanz in km) + `sensor.action_api_health` (Zeitstempel
  der letzten erfolgreichen Abfrage, Zähler für aufeinanderfolgende Fehler)
- `binary_sensor.action_product_recall_active` · `binary_sensor.action_weekly_deal_changeover`
- Pro Profil: `sensor.action_matches_<slug>` + `binary_sensor.action_alert_<slug>`
- `geo_location.*`-Marker für jede nahegelegene Filiale auf deiner HA-Karte

Die Sensoren für Angebote und Neuheiten listen im Attribut `items` die ersten 25 Produkte
(Titel, Artikelnummer, Link, Preis, regulärer Preis, Foto). Diese Vorschau ändert sich mit
jeder Aktualisierung und wird deshalb nicht in die Recorder-Historie geschrieben.

Dienste:

| Dienst | Beschreibung |
| --- | --- |
| `action_eu_discounter.refresh_data` | Erzwingt die sofortige Aktualisierung von Angeboten, Neuheiten, Rückrufen und Filialen |
| `action_eu_discounter.notify_profile` | Sendet die aktuellen Matches eines Profils über seinen Benachrichtigungskanal (`profile_id` + optional `force`) |
| `action_eu_discounter.receipt_search` | Durchsucht digitale Kassenbons per Stichwort / Artikelnummer / EAN (Konto nötig) |
| `action_eu_discounter.receipt_original` | Liefert die offiziellen Action.com-Daten und den QR-Payload eines ausgewählten Bons für die eingebettete Bonansicht |

Außerdem enthalten: ein [Bonsuche-Skript-Blueprint](blueprints/script/action_receipt_search.yaml)
und ein [Profil-Benachrichtigungs-Automation-Blueprint](blueprints/automation/action_notify_profile.yaml).

## 🏗️ Architektur

Saubere 4-Schichten-Architektur — der Domain-Kern hat null Framework-Abhängigkeiten und
ist vollständig ohne Home Assistant testbar:

1. **Presentation** (`custom_components/action_eu_discounter/*.py`) — Lifecycle,
   Config-Flow, Coordinator, Plattformen, Dienste.
2. **Application** (`application/use_cases.py`) — orchestriert Gateways + Domain-Services.
3. **Domain** (`domain/`) — reine Python-Modelle, Services (Wochenangebots-Kalender,
   Haversine, Match-Engine, Kassenbon-Filter, Digest-Renderer).
4. **Infrastructure** (`infrastructure/`) — `aiohttp`-Transport, Locale-Registry (20
   Märkte + Geo-Reverse), Next.js-App-Router-Flight-Payload-Parser, Gateways für
   Katalog / Filialen / Rückrufe / Auth.

**Netzwerklast pro Aktualisierung (alle 6 Stunden):** alle Seiten der Angebotsliste (etwa 7)
und der Neuheitenliste (etwa 10), komprimiert jeweils rund 70 KB; eine Anfrage pro Prospekt,
solange Action.com ihn nicht neu veröffentlicht; und eine Shop-Suche für die wenigen
Angebote, die nur im Prospekt stehen (höchstens einmal am Tag). Produktdetailseiten werden
nie aufgerufen.

Siehe [`AGENT.md`](AGENT.md) für die verifizierte Daten-Map (welche Endpunkte genutzt
werden, wie das Flight-Payload dekodiert wird, welche Teile bewusst als dokumentierte
Stubs offen bleiben).

## 🧪 Entwicklung

```bash
pip install -e ".[dev]" -r requirements-dev.txt
pytest                                   # Domain-, Parser- und Home-Assistant-Setup-Tests
ruff check custom_components tests       # Lint
python -I tests/live_api_validation.py   # Live-Checks gegen action.com
```

## 🙏 Danksagung

Die Wortmarke in `custom_components/action_eu_discounter/brand/logo*.png` ist das
offizielle Action.com-Logo, verwendet ausschließlich zur beschreibenden Identifikation im
Rahmen des EU-Markenrechts — siehe [`DISCLAIMER.md`](DISCLAIMER.md).

## 📝 Lizenz

[MIT](LICENSE) — der Integrations-Code ist frei wie Bier 🍻 (ironisch, denn bei Action.com
gibt's wirklich günstiges Bier 😉).

## 🧭 Action.com-Seitenleiste

Die Integration fügt standardmäßig ein gemeinsames **Action.com**-Panel zur Home-Assistant-Seitenleiste hinzu. Der Schalter dafür befindet sich unter **Einstellungen → Geräte & Dienste → Action.com → Optionen → Einstellungen** und ist beim Einrichten neuer sowie vorhandener Einträge aktiviert. Das Panel bündelt alle aktivierten, geladenen Ländershops; die Option kann pro Eintrag ausgeschaltet werden. Panel und Bonzugriff sind auf Home-Assistant-Administratoren beschränkt.

Die Tabs **Neuheiten** und **Angebote** zeigen die tatsächlich als neu bzw. wöchentliches Angebot gekennzeichneten Produkte. Angebote sind nach aktueller und nächster Woche gruppiert und zeigen ihren Gültigkeitszeitraum. Jede Kachel zeigt Foto, Kurzbeschreibung (Größe, Inhalt, Varianten) und Preis, Angebote zusätzlich den regulären Preis und die Ersparnis. Suche, Sortierung nach Name, Preis oder größter Ersparnis und – sobald ein Produktalarm Kategorien beobachtet – ein Kategorie-Filter helfen beim Finden. Auf dem Handy stehen die Produkte in zwei Spalten. Bei einem dunklen Theme liegen die Fotos auf einer gedämpften Fläche statt auf grellem Weiß. Im Kopf steht, wann der Katalog zuletzt aktualisiert wurde; **⟳** aktualisiert ihn. **Alles** und die Produktalarm-Tabs zeigen, welche Produkte zu jedem Alarmprofil passen; der Tab-Name verwendet den Spitznamen oder ersatzweise den Anzeigenamen der verknüpften Home-Assistant-Person.

Unter **Produktalarme verwalten** lassen sich Profile direkt im Panel hinzufügen, bearbeiten und entfernen. Suchbegriffe werden als Chips gepflegt. Die Kategorieauswahl ist ein echter, eingerückter Baum: Die Checkbox einer Hauptkategorie wählt alle Nachfahren aus; einzelne Unterkategorien lassen sich danach gezielt abwählen oder ergänzen. Unvollständig gewählte Äste zeigen einen Zwischenzustand. Jeder Produktalarm lässt sich pausieren und fortsetzen, ohne seine Einstellungen zu löschen. Benachrichtigungsaktionen bleiben in den Optionen des Config Entry konfigurierbar.

Der Tab **Kassenbons** bleibt für einen geladenen Ländershop auch ohne Anmeldung und vor dem ersten lokalen Bon verfügbar. Die Bonliste ist durchgehend scrollbar, neueste Käufe stehen oben; jede Zeile zeigt die auf dem Bon gedruckte Uhrzeit und die Filiale. Auf dem Handy öffnet ein Tipp den Bon auf ganzer Breite, **← Alle Kassenbons** führt zurück zur Liste. Ein Suchlauf meldet Treffer laufend, während die übrigen Bonpositionen asynchron durchsucht werden. Die Bonansicht verwendet die gespeicherten originalen Action.com-Bondaten und bietet eine Verknüpfung zur Action-App zur Verifizierung. **Bon-Datenbank leeren** löscht ausschließlich die lokalen SQLite-Archive der Integration; Kassenbons im Action.com-Konto bleiben erhalten.

<p align="center">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/offers-phone.gif" alt="Zwischen dieser und nächster Woche wechseln und nach größter Ersparnis sortieren" width="280">
  <img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/receipts-phone.gif" alt="Einen Kassenbon auf dem Handy öffnen, bis zum QR-Code scrollen und zurück zur Liste" width="280">
</p>
<p align="center"><sub>Die Produkte stammen aus dem öffentlichen Action.com-Katalog, die Kassenbons sind für diese Aufnahmen erfunden.</sub></p>

## Lovelace-Karten

Beide Karten werden beim Start von Home Assistant automatisch durch die Integration registriert. Eine manuelle Dashboard-Ressource ist nicht notwendig. Nach einem Update Browser bzw. Companion-App neu laden und eine Action.com-Karte über die Kartenauswahl hinzufügen oder YAML verwenden:

Die Wochenangebote-Karte gruppiert Produkte nach Angebotswoche, zeigt Zeitraum, Prospekt-Link sowie Preise mit regulärem Preis und Ersparnis und bietet Textsuche, Sortierung nach Name, Preis oder Ersparnis sowie responsives Kachel- und Listenlayout.

<p align="center"><img src="https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/assets/screenshots/weekly-deals-card.png" alt="Wochenangebote-Karte im Dashboard" width="390"></p>

```yaml
type: custom:action-weekly-deals-card
layout: grid
show_images: true
page_size: 30
current: true
next: true
```

```yaml
type: custom:action-receipts-card
page_size: 20
max_receipts: 0
```

Die Suche lädt zuerst die Bonübersicht und prüft dann die Artikelpositionen asynchron in Dreiergruppen. Treffer und Fortschritt erscheinen, während weitere Bons geprüft werden. Standardmäßig sind die ersten drei Positionen sichtbar; Artikelnummer und Preis werden aus den Action.com-Daten übernommen. **Details** blendet alle Positionen und Felder wie Bonnummer, Zwischensumme, Zahlungsart, MwSt., Rückgabefrist und Garantie ein; **Einklappen** blendet sie wieder aus. Straße, Ort und Kaufzeit erscheinen unter Datum und Filiale.

**Original Bon anzeigen** öffnet eine eingebettete Bonansicht aus der offiziellen Action.com-`ReceiptDetails`-Antwort. Sie erzeugt den QR-Code aus dem gelieferten `qrCode`-Payload und verwendet das offizielle `barcodeBase64Svg` als Barcode-Fallback. Die SQLite-Ablage speichert nur den einzelnen Bon samt Suchindex, niemals die umgebende Action.com-Seite, Menüs, Werbung oder Tracking-Markup. Bon-Datensätze werden mit leichter zlib-Komprimierung gespeichert, wenn dadurch weniger Speicher benötigt wird. Angesehene Bon-Details bleiben zwei Jahre gespeichert und können danach weiterhin gefunden werden, auch wenn Action.com ältere Bons aus dem Konto entfernt. **Bon-Datenbank leeren** löscht die lokalen Archive; Bons im Action.com-Konto bleiben bestehen. Das QR-Popup nutzt einen hellen Hintergrund und fordert Vollbild sowie Bildschirm-Wake-Lock an, sofern der Browser dies erlaubt; die Hardware-Helligkeit des Geräts kann eine Webseite nicht erzwingen.

Bei mehreren Integrationseinträgen `entry_id` angeben. Die Bonsuche ist für HA-Administratoren vorgesehen; private Bons werden nicht in Sensorattributen gespeichert.

### Native Filialzonen

Optional und **standardmäßig aus**: Mit **Zonen für Filialen in der Nähe anlegen** in den Integrationseinstellungen werden die nächstgelegenen Filialen als native Home-Assistant-`zone.*`-Einträge angelegt (75 m, aktiv, Filialsymbol), entsprechend Suchradius und Filiallimit. Da die Zonen aktiv sind, können Personen als „in einer Action-Filiale“ erscheinen und Zonen-Trigger auslösen – schalte die Option also nur ein, wenn du das möchtest. Die Geolocation-Entitäten gibt es in jedem Fall. Nur unveränderte, selbst erzeugte Zonen werden aktualisiert oder entfernt; bei einer leeren API-Antwort bleiben sie erhalten. Beim Ausschalten der Option oder beim Entfernen der Integration werden diese Zonen gelöscht; von dir bearbeitete Zonen bleiben bestehen.

### Auf action.com anmelden

1. Öffne in der Companion App **Einstellungen → Geräte & Dienste → Action.com → Neu konfigurieren** oder füge die Integration neu hinzu.
2. Wähle **Direkt anmelden** und gib deine Action.com-E-Mail-Adresse und dein Passwort ein. Home Assistant sendet einmalig einen HTTPS-POST an den Action.com-Endpunkt `/api/auth/login`.
3. Home Assistant speichert die Sitzung erst, wenn der Zugriff auf die digitale Kassenbon-API bestätigt ist.

Das Passwort steht nicht im Konfigurationseintrag, sondern im privaten Home-Assistant-Integrationsspeicher. So kann sich die Integration nach einem Core-Neustart automatisch erneut anmelden. Wenn Action.com den Login ändert oder du dein Passwort änderst, kannst du es unter **Neu konfigurieren** aktualisieren.

### Session-Cookie

Melde dich auf der Action.com-Website an. Kopiere in den Browser-Entwicklertools unter
**Netzwerk** den Wert des Request-Headers **Cookie** aus einer Anfrage an
`www.action.com` aus deiner angemeldeten Sitzung. Wähle bei der Einrichtung oder unter
**Neu konfigurieren** die Option **Session-Cookie**. Home Assistant prüft den
Kassenbonzugriff, bevor es den Cookie speichert.
