# Roadmap / TODO

Jeder Schritt ist ein eigener Commit. Nach einer Unterbrechung: `git log --oneline` und diese Liste prüfen, beim ersten offenen Punkt der höchsten Priorität weitermachen und danach `pytest` laufen lassen.

## Beta → 1.0 (erledigt mit v1.0.0, 6.11.2026)

Die Integration hat am Eco-HK 50 des Autors die beiden bisherigen Integrationen abgelöst (Dashboards, Energie-Dashboard). Für 1.0 fehlt:

- [x] **Kaltstart mitgeschnitten (31.10., v0.9.1):** Mitschnitt `~/hargassner-daq/kaltstart_2026-10-31.csv` mit Displayfotos abgeglichen (Displayuhr ca. 3 min vor). 9 → 3 „Zündung Start“ (~15 s, Saugzug spült, Förderung startet) → 4 „Zündung“ (zuerst „Brennk. füllen“: Einschub ~2,5 min; dann Zündheizung + Gebläse ~6 min) → 5 „Leistungsbrand“ (Leistung springt auf 100 %, F2-Bit ~15 s später). Vom Startsignal bis Leistungsbrand ~7,5 min.
- [x] **Zustandstabelle aus dem Service-Handbuch (v0.10.0):** Kap. 4.2 „Betriebszustände“ (Analogausgang Klemme 78/79): 1 AUS, 3 ZUENDPROBE, 4 ZUENDUNG, 5 LEISTUNGSBRAND, 6 GLUTERHALTUNG, 7 AUSBRAND, 9 ENTASCHUNG, 10 STB, 11 HAND, 12 STUECKHOLZ_NOTBETRIEB. Damit sind Code 7 (Abbrand) und Code 9 (Entaschung) geklärt.
- [x] **Code 7 = Abbrand:** laut Service-Handbuch (AUSBRAND), im Betrieb 31.10.–6.11. bei jedem Brennende vor „Aus“ beobachtet.
- [x] **Störungstexte Eco-HK (v0.10.0):** 418 Codes aus der Meldungsliste des Service-Handbuchs (`errors_eco_hk.py`, nur Nr. + Text). Handbuch und Auszug mit Ursache/Lösung liegen lokal in `~/hargassner-docs/` (nicht ins Repo, Urheberrecht).
- [ ] Bei der ersten echten Störung Code und Displaytext abgleichen.
- [ ] **Betriebsstunden gegen das Display prüfen:** Startwerte stammen aus der DAQ-Kopfzeile (30.10. früh) und sind vermutlich 1–2 h zu niedrig; nach einigen Tagen Zuwachs vergleichen.
- [x] **1 Woche Dauerbetrieb (31.10.–6.11.):** lokale Verbindung ohne Unterbrechung, Cloud-Ausfälle (4./5.11., bis ~3 h) selbst überbrückt, Hackgut-Bilanz plausibel (~100 kWh/d, ~31 kg/d), keine Log-Meldungen. Befund: Cloud-Verbindungssensor war bei Ausfall „nicht verfügbar“ statt „aus“ → in 1.0.0 korrigiert.
- [x] Release 1.0.0, Hinweis „Beta“ im README entfernt.
- [ ] Nach 1.0: Störungscodes bei der ersten echten Störung abgleichen.
- [x] **Zählerstände am 7.11. mit dem Display abgeglichen (v1.0.1):** Display 15:25 Heizung 6774, Zündung 278,3, Saugzug 8074,9, Einschub 4024,1 (Strom: 4024,09 ✓), Austragung 1886,0. HA lag zu niedrig (Brenner −7,7, Saugzug −6,0, Austragung −1,7, Zündung −0,2 h). Ursachen: (1) Startwerte vom 30.10. früh, gesetzt erst abends; (2) 2./3.11. 23:59–06:03 stand HA komplett still (auch andere Sensoren ohne Werte), der Kessel heizte in dieser Zeit; (3) beim HA-Neustart ging die Zählzeit seit dem letzten Speichern verloren (bis 60 s, nahezu täglicher Neustart ~06:00) → v1.0.1 speichert bei `homeassistant_stop`. Stream-Lücken > 3 s sind vernachlässigbar (gemessen 1,7 %). Werte per `set_operating_hours` auf Display + seit 15:25 gezählte Zeit gesetzt.
- [ ] **~14.11. erneut mit dem Display vergleichen:** Weicht der Brenner weiter ab, zählt „Betriebsstunden Heizung“ mehr Zustände (z. B. den ganzen Abbrand) als `wood_chip_burning`; dann Regel anpassen.
- [x] **Einschub-Zähler als `total_increasing` (v1.1.0):** Störungen filtert `runtime.py` (steigt nur und nie schneller als die Uhr; Reset erst nach 3 gleichen Zeilen). HA stellt die Statistik ohne eigene Migration um, per Recorder-Test geprüft.

## v1.1.0 (29.12.2026)

- [x] **Verbrauch nach Lücken nachtragen:** HA stand beim Autor fast jede Nacht ca. 23:45–06:00 still. Vom 31.10. bis 29.12. zählte der Kessel 153,5 h Einschub, die Integration nur 113,8 h (−26 %). Wärme, Hackgut und Lagerstand werden jetzt über `BSZ_ES_PEL` und das gelernte Verhältnis Volllast- zu Einschubminuten ergänzt (`fuel.py`), Einschubstunden exakt (`runtime.py`).
- [x] **Veraltete HA-Schnittstellen:** Climate `native_*` (alte Namen bis HA 2027.11), `DeviceInfo.as_dict()` (Entpacken bis 2027.12). Ältere HA-Versionen laufen weiter.
- [x] **CI gegen HA 2026.10 und 2026.12** (`pytest-homeassistant` ist das neue offizielle Testpaket).
- [x] **Reparaturhinweis:** Passt der Datenstrom nicht mehr und lässt sich nichts automatisch anpassen, erscheint ein HA-Reparaturhinweis. Ändert sich das Layout im laufenden Betrieb, lädt die Integration sich dafür selbst neu.
- [ ] Nach einigen Nächten prüfen: „Betriebsstunden Einschub“ muss im selben Zeitraum gleich stark steigen wie der Einschub-Zähler des Kessels; `caught_up_kwh` in den Diagnosedaten ansehen.
- [ ] Brenner, Zündung, Saugzug und Raumaustragung fehlen weiterhin für Zeiten ohne HA (kein Kesselzähler im Datenstrom). Nur schätzbar, daher offen.

## Erledigt (v0.1.0)

- [x] Lokaler DAQ-Datenstrom, Cloud-Steuerung, Verbrauchsmodell, Config-/Options-/Reauth-/Reconfigure-Flow, Diagnose, Übersetzungen de/en
- [x] Bekannte Cloud-Parameter: Kesselprogramm, Warmwasser-Soll, Raumtemperatur-Korrektur, Heizkurve Fußboden
- [x] Buttons für Cloud-Aktionen (Puffer/Warmwasser zwangsladen, Zirkulation einmalig)
- [x] Modell und Nennleistung aus dem Cloud-Gerätetyp
- [x] README mit Hinweis „ungetestet / vibecoded“, öffentliches Repo

## P1: vor dem ersten Test am echten Kessel

- [x] **DAQ-Datei auswerten** (Eco-HK 50, V30.0HAR.f): 133 Analogkanäle und 8 Digitalworte (32 Bit) → 141 Werte pro Zeile. Kanalnamen in `channels.py` zugeordnet, Test-Fixture `tests/fixtures/eco_hk_50_v30.0HAR.f.xml` (nur `<DAQPRJ>`-Block).
- [ ] **`Lagerstand HK` [m³] der Steuerung nutzen:** Kanal 132. Erscheint **nicht durch das Firmware-Update**: DAQ02787 (V30.0HAR.f, 30.10. 0:00) hat ihn noch nicht, DAQ02788 (30.10. ab 7:46, gleiche Firmware) schon. Ursache bestätigt: Der Kanal existiert nur, solange am Kessel die **Lagerbestandsberechnung** aktiv ist. Der Nutzer hat sie testweise aktiviert (Meldung „Lager leer“) und wieder deaktiviert. Beide Varianten liegen als Fixture vor (140 bzw. 141 Werte). Solange die Funktion aus ist, bleibt das eigene Verbrauchsmodell die Quelle für den Lagerstand. Prüfen, ob die Steuerung den Lagerstand selbst führt (Wert am Display vergleichen). Wenn ja, als Quelle für Lagerstand und Reichweite verwenden und das eigene Modell nur noch für Wärme und Verbrauch nutzen.
- [ ] **Bedeutung unsicherer Kanäle klären:** GBF (Glutbett, Einheit °), PLK/TLK (Luftklappen?), ER/AR Run (Einschub-/Ascherost?), Effizienz. Abgleich mit dem Display bzw. der PARAMLOG des Kessels.
- [x] **Cloud-Schreibzugriff absichern (30.10.):** Option „Werte über die Cloud ändern erlauben“, standardmäßig **aus**. Solange die Integration ungetestet ist, soll sie nicht versehentlich Sollwerte oder das Kesselprogramm ändern.
- [ ] **Nur eine Telnet-Verbindung:** Prüfen, ob der Touch-Tronic parallele Verbindungen erlaubt. Falls nicht, im Reconfigure-Flow den laufenden Client wiederverwenden, statt eine zweite Verbindung zu öffnen.
- [x] **Hintergrund-Task sauber anbinden (v1.1.0):** Der Telnet-Task läuft über `entry.async_create_background_task`, HA beendet ihn beim Entladen und Herunterfahren. Dazu behoben: Die Wartezeit vor dem Neuverbinden blieb nach mehreren Abbrüchen dauerhaft bei 60 s, und ein unerwarteter Fehler beendete den Task lautlos.
- [x] **Code-Review** (`/code-review high`, 30.10.): 10 Befunde
- [x] **Review-Befunde behoben (30.10.):** (1) Fuel-Store wird bei laufendem Brenner nie gespeichert, (2) Reconfigure aktualisiert die unique_id nicht, (3) Diagnose zeigt den Anlagennamen, (4) Telnet-Task läuft bei Setup-Fehler weiter, (5) Climate „Aus“ wird still zu Automatik, (6) Widget-ID-Kollisionen, (7) kaputte Cloud-Antworten als unbekannter Fehler, (8) ValueError im Config-Flow, (9) Host nicht getrimmt, (10) doppeltes Neuladen

## P2: während und nach dem ersten Test

- [~] **Zustandscodes ZK beim Eco-HK (v0.8.0):** 1 = Aus, 5 = Leistungsbrand (Display bestätigt), 7 = Abbrand (Mitschnitt 30.10. 18:02–20:01, `~/hargassner-daq/zk_log.csv`: Förderung 0, O₂ → 20 %, F2 fällt, dann Code 1; Displaytext noch bestätigen). Brenner aktiv = F2-Bit oder Code 5 oder Zündheizung. Wärme/Hackgut zählen Leistung nur bei Code 5 oder Förderung > 0 (Leistung meldet im Abbrand 100 %). Offen: Codes für Zündung/Start (Brennstart mitschneiden), Displaytexte.

- [x] **Betriebsstunden (v0.6.0):** pro Komponente sekundengenau aus dem Live-Strom gezählt (`runtime.py`), `total_increasing` → HA-Statistik pro Tag/Woche/Monat. „Zählerstand …“ (Startwert + gezählt, ohne Statistik) für Brenner, Zündung, Saugzug, Raumaustragung; Aktion `set_operating_hours`. Einschub-Zählerstand direkt vom Kessel (`BSZ_ES_PEL`). Offen: echte Laufzeiten im Brennbetrieb gegen Kesseldisplay prüfen.

- [x] **Raumtemperatur TRA_x ohne Raumfühler (v1.1.0):** Platzhalter 20,0 °C wird als „unbekannt“ gemeldet, bis der Wert einmal abweicht (`rooms.py`). Am Eco-HK 50 des Autors ohne Fühler zwei Monate konstant 20,0; `FR_x Zustand` taugt nicht als Fühler-Status (auch bei nicht vorhandenen Heizkreisen 1).
- [x] **Cloud nachträglich aktivieren (v0.5.0):** Neu konfigurieren → Hargassner-Cloud. Bugfix: Im Einrichtungsdialog hat ein standardmäßig ausgeschalteter Schalter eingegebene Zugangsdaten verworfen; der Schalter ist entfernt. Falsches Passwort (OAuth 400 `invalid_grant`) wird jetzt als Anmeldefehler erkannt. Live gegen das echte Konto geprüft.
  - Ursprünglich: Derzeit nur bei der Ersteinrichtung möglich. Für die Ablösung der alten Cloud-Integration (Thermostate, Sollwerte, Betriebsart) einen Weg über Reconfigure oder Optionen anbieten.

- [x] **Installation in echtem HA (30.10., v0.4.0):** über HACS, Template-Feld leer → automatisch erkannt, 0 abgelehnte Datensätze. Parallel läuft eine zweite Telnet-Integration am selben Kessel → **mehrere Telnet-Verbindungen sind möglich**.
- [ ] **Vergleich mit anderer Telnet-Integration:** Kesselzustand/-temperatur gleich; Rauchgas, Puffer oben und Außentemperatur weichen dort ab (unsere Werte sind gegen die Cloud geprüft). Nutzer entscheidet über Umstellung von Dashboards (Verlauf beachten).
- [x] **Nennleistung ohne Cloud (v1.1.0):** Modell aus der Kopfzeile (`KT=Eco-HK 50`), wenn die ganze DAQ-Datei eingefügt wird, sonst eigener Schritt in der Einrichtung. Die 30 kW werden bei neuen Einträgen nicht mehr still angenommen. Offen: Format der Kopfzeile an einer weiteren DAQ-Datei prüfen.

- [x] **DAQ-Template optional (30.10., v0.4.0):** Geprüfte Templates liegen in `custom_components/hargassner_hk/templates/`. Die Erkennung akzeptiert nur Template plus verifizierte Stromkorrektur und prüft Zustand und Kesseltemperatur auf Plausibilität. Automatisch gewählte Templates folgen Layoutänderungen selbst (3 gleich lange Zeilen nötig). Offen: verwaiste Entität „Lagerstand HK“, wenn die Lagerbestandsberechnung wieder ausgeschaltet wird.

- [x] **Erster Live-Lesetest (30.10.):** Strom erreichbar, 143 Werte statt 140 → Korrektur für 3 zusätzliche Werte (`STREAM_QUIRKS` in `daq.py`), gegen die Cloud verifiziert. Stb, NotAus und SK_* sind Ruhestromkontakte (invertiert). BRT, Wasserdruck und ATÜ liefern Platzhalter (bei Hackgut standardmäßig aus). Echte Zeile als Fixture `tests/fixtures/eco_hk_50_live_line.txt`.
- [ ] **Unsichere Position des ersten Zusatzwerts** (ExtHK-Block, Index 78–80): betrifft nur externe Heizkreise. Klären, sobald jemand mit ExtHK meldet.

- [x] **Zustands- und Störungscodes verifizieren:** für den Eco-HK aus dem Service-Handbuch übernommen (siehe oben).
- [x] **Raumtemperatur im Thermostat (v1.1.0):** Climate nutzt den lokalen Messwert des Heizkreises statt `measurements` (kein zusätzlicher Cloud-Abruf). Mit echtem Raumfühler noch ungetestet.
- [ ] **Verbrauchsmodell kalibrieren:** Nach der nächsten Hackgut-Lieferung berechnete und tatsächliche Menge vergleichen, die Standardwerte für Heizwert und Schüttdichte prüfen.
- [ ] **Cloud-Leistung als Ersatz:** Fällt der lokale Datenstrom aus, die Verbrauchsberechnung mit `heater.efficiency` (= Leistung %, 5-Minuten-Raster) weiterführen.
- [x] **Reparatur-Hinweis bei Template-Abweichung (v1.1.0):** Die Kanalliste ändert sich nicht nur bei Firmware-Updates, sondern auch durch Einstellungen am Kessel (belegt: +1 Kanal bei gleicher Firmware). Passt der Datenstrom dauerhaft nicht, ein HA-Repair-Issue mit Verweis auf „Neu konfigurieren“ anlegen und die Anzahl erwarteter und empfangener Werte nennen.
- [ ] **Betriebsstunden:** Der Kopfteil der DAQ-Datei enthält Zähler (STEUERUNG, HEIZUNG, ZUENDUNG, SAUGZUG, EINSCHUB, AUSTRAG …). Prüfen, ob dieselben Werte im Telnet-Strom stehen (`BSZ_*`-Kanäle). Sonst beim Neu-Einlesen des Templates als Momentaufnahme übernehmen.
- [ ] **Recorder-Last prüfen:** Wie viele Entitäten sind aktiv, wie groß wird die Datenbank? Gegebenenfalls weitere Kanäle standardmäßig deaktivieren.

## P3: Qualität und Veröffentlichung

- [ ] **Tests ergänzen:** Cloud-Client (Login, Token-Refresh, 401-Wiederholung), Reauth-, Reconfigure- und Options-Flow, Diagnose, Climate. Ziel: über 90 % Abdeckung, kein Modul unter 80 %.
- [x] **CI mit GitHub Actions (30.10.):** `hassfest`, HACS-Validierung (`hacs/action`) und `pytest` bei jedem Push auf `main` und bei Pull Requests. Lokal zusätzlich ein Pre-Commit-Hook (Tests und Prüfung auf persönliche Daten).
- [ ] **Linting:** `ruff` mit Konfiguration einführen und in die CI aufnehmen.
- [x] **Lizenz:** Apache-2.0.
- [x] **Releases (ab v0.9.0):** Versionsnummer in `manifest.json`, Git-Tag und GitHub-Release mit Changelog. HACS zeigt Releases als Updates an; Commits ohne Release erscheinen dort nicht mehr.
- [x] **Brand-Icon (v0.9.0):** eigenes Motiv (Flamme über Hackschnitzeln), kein Hargassner-Logo. Liegt in `custom_components/hargassner_hk/brand/` (neuere HA-Versionen laden es dort direkt, geprüft mit 2026.10), Quellen in `docs/logo/`.
- [ ] Optional: Icon zusätzlich an `home-assistant/brands` schicken, damit es auch HACS und ältere HA-Versionen zeigen.
- [ ] **Config-Entry-Migration vorbereiten:** Entity-IDs hängen an Kanalnamen. Benennt eine neue Firmware Kanäle um, sollen Verläufe über `async_migrate_entry` erhalten bleiben.

## Später / Ideen

- [ ] Zeitprogramme (Heizzeiten, Warmwasser, Zirkulation) lesen und anzeigen, eventuell als HA-Kalender
- [ ] Störungsverlauf aus `/installations/{id}/events` als HA-Ereignisse (Logbuch, Automationen)
- [ ] Reiner Cloud-Modus für Anlagen ohne LAN-Zugang (mit 5-Minuten-Raster)
- [ ] Beispiel-Dashboard (Lovelace) für Kessel, Puffer und Lager
- [ ] Unterstützung weiterer Hargassner-Hackgutkessel (Magna, WTH) über Nutzer-Templates

## Erkenntnisse aus der Cloud-API (Eco-HK 50, Firmware V30.0HAR.f)

- Für Kundenkonten freigegeben: `/installations/{id}/widgets`, `/devices/{id}/metric-fields`, `/devices/{id}/measurements`, `/installations/{id}/events`. Gesperrt (403): `/devices/{id}/parameters`, `/installations/{id}/devices/{id}/features`.
- Keine Hackgut-Kanäle in der Cloud (kein Saugzug, keine Austragung, Asche oder Motorströme). `heater.fuel_stock` ist beim HK `null`. Hackgut-Werte gibt es nur lokal (DAQ).
- `heater.efficiency` ist laut Web-App die **Leistung in %**, nicht der Wirkungsgrad.
- Widgets: HEATER (`program`: PROGRAM_OFF/BOILER/AUTOMATIC/STOP_FIRING), BUFFER (Aktion `force_charging`), HEATING_CIRCUIT_RADIATOR/FLOOR (`room_temperature_correction`, `steepness` bzw. `steepness_floor`), BOILER (`boiler_temperature_target`, Aktionen `force_charging`, `one_time_circulation`).
- Aktionen: POST auf `actions.<name>.resource`. Die Web-App schreibt Parameter auch über `PATCH /devices/{id}/parameters/{p}` mit `If-Match`-ETag. Ob das für Kundenkonten erlaubt ist, wurde nicht geprüft (nur das Lesen der Liste ergab 403).
- Der Gerätetyp steht in `installations[].devices[].type` (z. B. „Eco-HK 50“).
- Die Cloud aktualisiert alle 300 s (`meta.refresh`).
