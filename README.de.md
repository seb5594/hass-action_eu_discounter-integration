<div align="center">

<img src="custom_components/action_eu_discounter/brand/logo.png" alt="Action" width="320" />

# Action (European Discounter) für Home Assistant

🇩🇪 Deutsch · [🇬🇧 English](README.md)

[![HACS · Marketplace](https://img.shields.io/badge/HACS-Marketplace-41BDF5?logo=home-assistant&logoColor=white)](https://my.home-assistant.io/redirect/hacs_repository/?owner=seb5594&repository=hass-action_eu_discounter-integration&category=integration)
[![Mindest-Home-Assistant](https://img.shields.io/badge/HA-%E2%89%A5%202025.8-03a9f4?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![action.com API](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/seb5594/hass-action_eu_discounter-integration/main/.github/api_status_badge.json)](.github/api_status.json)
[![Tests](https://img.shields.io/badge/tests-32%20bestanden-157F71)](tests/)
[![Lizenz MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Buy me a Beer](https://img.shields.io/badge/Support-Buy%20me%20a%20B̶e̶e̶r̶-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/seb5594)
[![PayPal](https://img.shields.io/badge/Support-PayPal-0070BA?logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=QMQPNRENXDN26)

</div>

> **⚠️ Hinweis / Inoffizielles Projekt.** Diese Integration steht in **keiner**
> Verbindung zu Action, wird von Action weder unterstützt noch autorisiert. Alle Marken,
> Logos und Namen von Action verbleiben beim jeweiligen Rechteinhaber. Die vollständige
> rechtliche Erklärung findest du in [`DISCLAIMER.md`](DISCLAIMER.md).

---

🛒 **Europas liebsten Non-Food-Discounter in Home Assistant holen.** Diese Integration
verwandelt den öffentlichen Katalog von [action.com](https://www.action.com/) in echte
HA-Entitäten: Wochenangebote, Neuheiten, saisonale „Momente", Produktrückrufe, die
nächstgelegenen Filialen auf deiner Karte — und **personalisierte Alarme** für dich,
deine Partnerin, deine Eltern oder wen auch immer du informieren möchtest.

## ✨ Highlights

- 🌍 **20 europäische Märkte** automatisch erkannt aus deiner `zone.home`, dem HA-Land
  und der Zeitzone (`de-de`, `de-at`, `de-ch`, `nl-nl`, `nl-be`, `fr-fr`, `fr-be`,
  `fr-ch`, `fr-lu`, `es-es`, `pt-pt`, `it-it`, `it-ch`, `pl-pl`, `cz-cs`, `sk-sk`,
  `hr-hr`, `sl-si`, `ro-ro`, `bg-bg`).
- 🗺️ **Filialen auf der Karte** — Action veröffentlicht sein komplettes europäisches
  Netz von ~3 700 Filialen als ein einziger Koordinaten-Datensatz; wir wählen die
  nächstgelegenen rund um dein Zuhause per Haversine-Formel, mit Ein-Klick-Google-Maps-
  Routenlink.
- 🏷️ **Wochenangebote, 🆕 Neuheiten, 🎄 Momente, ⚠️ Produktrückrufe** — alles
  sprach-agnostisch, funktioniert in jedem Markt ohne hartkodierte deutsche Slugs.
- 👨‍👩‍👧 **Multi-Profil-Alarme:** nur **ein** Action-Konto pro Config-Entry, aber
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
  des letzten grünen Laufs. Ändert Action sein Markup, siehst du (und ich) das sofort.


Filialdetails: Falls Action keine eindeutige Filial-URL liefert, werden ausschließlich öffentliche Filialkoordinaten (nicht die Home-Zone) zur einmaligen, zwischengespeicherten Abfrage bei Overpass verwendet. Adressen und Öffnungszeiten können aus [OpenStreetMap](https://www.openstreetmap.org/copyright) stammen; fehlende Daten werden nicht erfunden. Daten © OpenStreetMap-Mitwirkende.

## 📦 Installation

### Home Assistant Marketplace (ab 2026.11)

1. Öffne **Einstellungen → Marketplace → Über Link hinzufügen** und gib
   `https://github.com/seb5594/hass-action_eu_discounter-integration` ein.
   Verbinde GitHub, wenn Home Assistant danach fragt. Wähle bei Bedarf **Integration**.
2. Öffne **Action (European Discounter)** im Marketplace und wähle **Installieren**
   oder **Aktualisieren**. Der Marketplace lädt das Release-Archiv selbst herunter.
3. Starte Home Assistant neu, wenn er dazu auffordert. Füge bei einer Erstinstallation
   **Action (European Discounter)** unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** hinzu.

Auf älteren Home-Assistant-Versionen mit HACS kannst du dieselbe URL unter
**HACS → Benutzerdefinierte Repositorys** mit der Kategorie **Integration** hinzufügen.

### Manuell

Lade `action_eu_discounter.zip` von der [Release-Seite](https://github.com/seb5594/hass-action_eu_discounter-integration/releases/latest).
Entpacke den Inhalt in `config/custom_components/action_eu_discounter/`, sodass
`manifest.json` direkt in diesem Ordner liegt. Starte Home Assistant neu.

## 🔐 Vier Wege, sich bei Action anzumelden

Jeder Pfad verifiziert die entstandene Session gegen den lokalisierten
Action-Konto-Hub, bevor gespeichert wird. **Dein Passwort wird nie in Home Assistant abgelegt.**

| Weg | Am besten für | Was er nutzt |
| --- | --- | --- |
| 🔐 **Direkt anmelden** *(neu, Standard)* | Jede Installation — Core, Container, Supervisor, HA Companion App | Ein einziger HTTPS-POST an `/api/auth/login`. Kein Worker, kein Browser. Erfolgreiche Zugangsdaten: unter 3 s. |
| 🪄 **Im eigenen Browser öffnen** *(neu)* | Smartphone-Nutzung, oder wer das Passwort lieber nicht in HA eingibt | Nutzt Dynamic Browser Helper v2: Du meldest dich bei Action im eigenen Browser an, tippst ein per-Anfrage-Lesezeichen und das Session-Cookie fließt per same-origin HA-URL zurück. Funktioniert prima in der Companion App. |
| 💻 **Managed Browser Worker** | Home Assistant OS / Supervisor mit Chromium-Add-on, oder DBH-Worker-Companion | Steuert einen echten Browser gegen das lokalisierte Action-Formular. Bleibt für Installationen, wo der direkte POST blockiert ist. |
| 🍪 **Session-Cookie** *(Experten)* | Skripte / headless Workflows | Füge ein selbst erfasstes Cookie ein. |

**Automatische Rückfallebene:** Löst die direkte Anmeldung Actions unsichtbare
reCAPTCHA-Prüfung aus (HTTP 403 oder `LOGIN_ERROR_RECAPTCHA`), springt der Config-Flow
direkt zum Browser-Capture-Pfad, sofern Dynamic Browser Helper v2 installiert ist.

## 🚀 Schnellstart

Die geführte Einrichtung dauert unter einer Minute:

1. **🛒 Storefront wählen.** Vorausgewählt aus deiner HA-`zone.home`, Land und Zeitzone
   — nur ändern, wenn die Vorauswahl nicht stimmt.
2. **🔐 Kontowahl.** Du kannst den Login komplett überspringen — **alle öffentlichen
   Funktionen** (Filialkarte, Angebote, Neuheiten, Rückrufe, Profil-Alarme)
   funktionieren **ohne** Action-Konto. Nur Bonsuche und Favoriten brauchen eins.
3. **🔑 Anmeldung (optional).** Wähle **Mit E-Mail und Passwort anmelden**. [Anmeldung und Browser einrichten](#auf-actioncom-anmelden).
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
| 🔎 **Stichworte** | Kommagetrennt, case-insensitive gegen Titel / Code / EAN / Kategoriename abgeglichen |
| 🗂️ **Kategorien** | Kategorie-Slugs (`multimedia`, `essen--trinken`, …) oder deren Anzeigenamen |
| 🆕 **Neuheiten beobachten** / 🏷️ **Wochenangebote beobachten** | Pro Quelle schaltbar |
| 📅 **Zeitraum Angebote** | Nur aktuelle Woche, oder aktuelle + nächste Woche (nächste Woche kommt aus der Action-App und bleibt ein experimenteller Haken) |
| 📣 **Benachrichtigungs-Service** *(optional)* | JEDER Home-Assistant-Service: `notify.mobile_app_alex`, `script.benachrichtige_partnerin`, `telegram_bot.send_message`, `notify.familien_gruppe`, … |
| ⚙️ **Benachrichtigungs-Daten-Template** *(YAML, optional)* | Freies YAML als Service-Payload. Immer verfügbar: `{{ title }}` und `{{ message }}` |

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
Das **ist** bereits ein Smart-Link: Action veröffentlicht ein [Android-App-Links-Manifest](https://www.action.com/.well-known/assetlinks.json)
(Paket `com.action.consumerapp`) sowie ein [iOS-Universal-Links-Manifest](https://www.action.com/.well-known/apple-app-site-association),
daher öffnet dieselbe URL auf **Smartphones direkt die Action-App (falls installiert)**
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
  title: "Neue Action-Treffer für dich 💙 ({{ match_count }})"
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
klickbar und öffnet die Action-App) und allem, was du unter `data:` ergänzt hast.
Kombiniert mit der mitgelieferten Automation-Blueprint
([`blueprints/automation/action_notify_profile.yaml`](blueprints/automation/action_notify_profile.yaml))
wird eine Nachricht nur bei *neuen* Matches ausgelöst.

## 📡 Entitäten & Dienste

Pro Config-Entry bekommst du:

- `sensor.action_weekly_deals` · `sensor.action_new_arrivals` · `sensor.action_product_recalls`
- `sensor.action_nearest_store` (Distanz in km) + `sensor.action_api_health` (Zeitstempel
  der letzten erfolgreichen Abfrage, Zähler für aufeinanderfolgende Fehler)
- `binary_sensor.action_product_recall_active` · `binary_sensor.action_weekly_deal_changeover`
- Pro Profil: `sensor.action_matches_<slug>` + `binary_sensor.action_alert_<slug>`
- `geo_location.*`-Marker für jede nahegelegene Filiale auf deiner HA-Karte

Dienste:

| Dienst | Beschreibung |
| --- | --- |
| `action_eu_discounter.refresh_data` | Erzwingt die sofortige Aktualisierung von Angeboten, Neuheiten, Rückrufen und Filialen |
| `action_eu_discounter.notify_profile` | Sendet die aktuellen Matches eines Profils über seinen Benachrichtigungskanal (`profile_id` + optional `force`) |
| `action_eu_discounter.receipt_search` | Durchsucht digitale Kassenbons per Stichwort / Artikelnummer / EAN (Konto nötig) |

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

Siehe [`AGENT.md`](AGENT.md) für die verifizierte Daten-Map (welche Endpunkte genutzt
werden, wie das Flight-Payload dekodiert wird, welche Teile bewusst als dokumentierte
Stubs offen bleiben).

## 🧪 Entwicklung

```bash
pip install -e ".[dev]"
pytest                                   # reine Domain- + Parser-Tests
ruff check custom_components tests       # Lint
python -I tests/live_api_validation.py   # Live-Checks gegen action.com
```

## 🙏 Danksagung

Die Wortmarke in `custom_components/action_eu_discounter/brand/logo*.png` ist das
offizielle Action-Logo, verwendet ausschließlich zur beschreibenden Identifikation im
Rahmen des EU-Markenrechts — siehe [`DISCLAIMER.md`](DISCLAIMER.md).

## 📝 Lizenz

[MIT](LICENSE) — der Integrations-Code ist frei wie Bier 🍻 (ironisch, denn bei Action
gibt's wirklich günstiges Bier 😉).

## Lovelace-Karten

Beide Karten werden beim Start von Home Assistant automatisch durch die Integration registriert. Eine manuelle Dashboard-Ressource ist nicht notwendig. Nach einem Update Browser bzw. Companion-App neu laden und eine Action-Karte über die Kartenauswahl hinzufügen oder YAML verwenden:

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

Bei mehreren Integrationseinträgen `entry_id` angeben. Die Bonsuche ist für HA-Administratoren vorgesehen; private Bons werden nicht in Sensorattributen gespeichert.

### Native Filialzonen

Die nächstgelegenen Filialen werden zusätzlich als native Home-Assistant-Entitäten `zone.*` angelegt (75 m, aktiv, Filialsymbol), entsprechend Suchradius und Filiallimit. Die bisherigen Geolocation-Entitäten bleiben erhalten. Nur unveränderte, selbst erzeugte Zonen werden aktualisiert oder entfernt; bei einer leeren API-Antwort bleiben sie erhalten. Nach einem Neuladen bleiben Zonen erhalten, beim Entfernen der Integration werden unveränderte Zonen gelöscht.

### Auf action.com anmelden

1. Öffne in der Companion App **Einstellungen → Geräte & Dienste → Action → Neu konfigurieren** oder füge die Integration neu hinzu. Wähle **Mit E-Mail und Passwort anmelden**.
2. Wenn Home Assistant OS ein Anmeldefenster benötigt, folge dem Repository-Link im Dialog. Installiere **Dynamic Browser Helper – Login browser** im App-Store und starte die App. Gehe im Action-Dialog weiter. Ein separates Anbieterprofil ist dafür nicht erforderlich.
3. Gib deine Action-E-Mail-Adresse und dein Passwort ein. Die Integration öffnet die regionale Action-Website und sendet deren Anmeldeformular einmal ab. Wenn Action eine weitere Eingabe verlangt, tippe auf **Action-Anmeldefenster öffnen**. Du kannst dieselbe Sitzung direkt am Smartphone bedienen. Kehre anschließend zur Einrichtung zurück und tippe auf **Absenden**.

Home Assistant speichert die Sitzung erst, wenn die Kassenbon-API den Zugriff bestätigt. Das Passwort wird nicht im Konfigurationseintrag gespeichert. Bei einer abgelaufenen Sitzung kannst du dich unter **Neu konfigurieren** erneut anmelden.

Auf einem Linux-System mit installiertem Chromium kann Home Assistant das Formular ohne App im Hintergrund ausfüllen. Die interaktive Ansicht am Smartphone verwendet die Login-browser-App unter Home Assistant OS. Die manuelle Cookie-Option bleibt für bestehende Installationen verfügbar.

### Action-OAuth-Anmeldung mit Dynamic Browser Helper

Du benötigst [Dynamic Browser Helper](https://github.com/seb5594/hass-dynamic_browser_helper-integration)
auf Home Assistant 2025.11.1 oder neuer und einen von Action freigegebenen OAuth-Client
für den Authorization Code Flow mit PKCE S256. Der Client braucht die Scopes `openid offline_access` und Zugriff auf digitale Kassenbons.
Registriere bei aktiviertem My Home Assistant `https://my.home-assistant.io/redirect/oauth`
als Rückgabe-URI. Verwende sonst die Frontend-URL deiner Home-Assistant-Instanz mit
`/auth/external/callback`. Hinterlege die von Action ausgestellte Client-ID und das Client-Secret
unter **Einstellungen → Geräte & Dienste → ⋮ → Anwendungszugangsdaten**.

Richte im Dynamic Browser Helper ein Anbieterprofil mit beliebiger Profil-ID,
der aufrufenden Domain `action_eu_discounter` und dieser exakten HTTPS-Start-URL ein:

```text
https://gigya-api.login.action.com/oidc/op/v1.0/4_biN1HflUZMQEQFsg9m60VA/authorize
```

Wähle beim Einrichten von Action oder unter **Neu konfigurieren** die Option
**Action (OAuth)**. Öffne im Helper-Panel den Anbieter. Melde dich auf
der Action-Website an und erledige dort etwaige Prüfungen. Home Assistant setzt den Action-Flow
fort, prüft den Zugriff auf digitale Kassenbons und speichert das Konto. Öffne die Einrichtung
oder Neukonfiguration nach Ablauf oder Abbruch erneut. Diese Methode verwendet den
signierten OAuth-Callback und funktioniert ohne Supervisor oder Browser-Add-on.

### Interaktive Action-Anmeldung über das Chromium-Add-on

Dieser Weg nutzt die reguläre Action-Webseite und setzt Home Assistant mit Supervisor
voraus. Füge das [Add-on-Repository von Mincka](https://github.com/mincka/ha-addons)
im Home-Assistant-App-Store hinzu und installiere **Chromium**. Setze in der
Add-on-Konfiguration `CHROMIUM_REMOTE_DEBUGGING` und `WEB_AUTHENTICATION` auf `"1"`.
Lege unter `WEB_AUTHENTICATION_USERNAME` und `WEB_AUTHENTICATION_PASSWORD` die
Zugangsdaten für die Chromium-Oberfläche fest. Lasse den Debugging-Port unter
**Netzwerk** deaktiviert. Home Assistant verwendet die interne Add-on-Adresse.
Starte Chromium oder starte das Add-on nach einer Konfigurationsänderung neu.

Wähle beim Hinzufügen der Integration **Im Chromium-Add-on anmelden**. Bei einer
bestehenden Integration findest du den Punkt unter **Neu konfigurieren**. Öffne das
Add-on in einem neuen Tab und melde dich im neuen Chromium-Fenster bei Action an.
Action verarbeitet dein Passwort und eine gegebenenfalls angezeigte Prüfung. Kehre
danach zum Home-Assistant-Dialog zurück und wähle **Absenden**, um den Zugriff auf
deine Kassenbons freizugeben und prüfen zu lassen.

Für jeden Anmeldeversuch steht das Browserfenster bis zu zehn Minuten offen.
Home Assistant verwendet die bestätigte Action-Sitzung für deine Kassenbons.
Wenn Action die Sitzung beendet, kannst du sie über **Neu konfigurieren** erneuern.

### Session-Cookie

Melde dich auf der Action-Website an. Kopiere in den Browser-Entwicklertools unter
**Netzwerk** den Wert des Request-Headers **Cookie** aus einer Anfrage an
`www.action.com` aus deiner angemeldeten Sitzung. Wähle bei der Einrichtung oder
unter **Neu konfigurieren** die Option **Session-Cookie verwenden**. Home Assistant
prüft den Kassenbonzugriff, bevor es den Cookie speichert.

Bereits verknüpfte OAuth-Konten können ihre Sitzung weiterhin erneuern.
