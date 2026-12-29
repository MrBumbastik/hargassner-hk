![HK Hackgut](https://raw.githubusercontent.com/MrBumbastik/hargassner-hk/main/custom_components/hargassner_hk/brand/icon.png)

# Hargassner HK – Home Assistant Integration für Hackgutkessel

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
![Status](https://img.shields.io/badge/Status-stabil%20(1%20Anlage)-brightgreen.svg)
![Version](https://img.shields.io/badge/Version-1.1.0-blue.svg)
![Vibecoded](https://img.shields.io/badge/vibecoded-KI--generiert-blueviolet.svg)

**🇩🇪 [Deutsch](#deutsch) · 🇬🇧 [English](#english)**

# Deutsch

> [!IMPORTANT]
> **Version 1.0: läuft seit Ende Oktober 2026 im Alltag an einer Anlage. Bitte lesen, bevor du es installierst.**
>
> - **Vibecoded:** Der Code wurde weitgehend von einer KI (Claude) geschrieben, im Dialog mit mir. Ich habe ihn nicht Zeile für Zeile geprüft. Es gibt über 150 automatische Tests und eine CI (Tests, hassfest, HACS-Prüfung).
> - **Getestet an einem Eco-HK 50, Firmware V30.0HAR.f:** Lokaler Datenstrom und Cloud laufen dort produktiv und haben die bisherigen Hargassner-Integrationen samt Dashboard und Energie-Dashboard ersetzt. Die Messwerte wurden mit der Hargassner-Cloud abgeglichen. Ein Schreibtest über die Cloud (Warmwasser-Solltemperatur ändern und zurücksetzen) war erfolgreich.
> - **Andere Modelle und Firmwares sind ungetestet.** Kanalzuordnung, Zustands- und Störungscodes können dort abweichen.
> - **Zustands- und Störungscodes des Eco-HK** stammen aus dem Service-Handbuch Eco-HK 20-60 von Hargassner; Start, Zündung und Leistungsbrand sind zusätzlich am Display bestätigt, Abbrand und Entaschung im Betrieb beobachtet. Eine echte Störung ist an der Testanlage noch nicht aufgetreten.
> - Die Cloud-Funktionen können **Werte in deinen Kessel schreiben**, zum Beispiel Sollwerte, Betriebsarten und das Kesselprogramm. Das ist **standardmäßig gesperrt** und muss in den Optionen ausdrücklich erlaubt werden („Werte über die Cloud ändern erlauben“). Die Verantwortung liegt bei dir.
>
> Wie die Integration erprobt wurde und was noch offen ist, steht unter [Erprobung](#erprobung). Rückmeldungen von weiteren Anlagen sind sehr willkommen, vor allem Diagnosedaten und Zustandscodes mit dem zugehörigen Displaytext.

Inoffizielle Integration für **Hargassner Hackschnitzelkessel (Eco-HK)** mit Touch-Tronic-Steuerung.

- **Lokal lesen:** Der Datenstrom des Kessels (LAN, Telnet-Port 23) liefert jede Sekunde alle Messwerte. Das funktioniert ohne Cloud und ohne Internet.
- **Über die Cloud steuern (optional):** Raumsollwerte, Heizkurve, Heizgrenzen und Betriebsarten der Heizkreise werden über das Hargassner-App-Konto gesetzt.
- **Hackgut-Bilanz:** Erzeugte Wärme (fürs Energie-Dashboard), Hackgutverbrauch in kg und SRM, Lagerstand und Reichweite in Tagen.

> ⚠️ Nicht von Hargassner unterstützt. Die Cloud-API ist aus der App rekonstruiert und kann sich jederzeit ändern.

## Unterschiede zur Pellet-Integration `hargassner`

| | `hargassner` (Cloud) | `hargassner_hk` |
|---|---|---|
| Datenquelle | nur Cloud, Abfrage alle 60 s | lokaler Datenstrom + optional Cloud |
| Werte | rund 15 Widget-Werte | alle Kanäle des DAQ-Templates (100+) |
| Hackgut-spezifisch | – | Saugzug, O₂, Rauchgas, Motorströme (Raumaustragung, Ascheaustragung, Schieberost), Störungstexte |
| Verbrauch | Lagerstand in kg (aus der Cloud) | Wärme in kWh, Verbrauch in kg/SRM, Lagerstand, Reichweite |
| Sprache | Namen fest auf Französisch | Übersetzungen Deutsch/Englisch |
| Betriebsstunden | – | je Komponente, mit Statistik, abgleichbar mit dem Display |
| Fehlerfälle | – | Neu konfigurieren (lokal / Cloud getrennt), Reauth bei falschem Passwort, Diagnosedaten |

Beide Integrationen laufen parallel, da sie verschiedene Domains haben.

### Umstieg von einer anderen Hargassner-Integration

1. `hargassner_hk` zusätzlich einrichten und ein paar Tage parallel laufen lassen.
2. Dashboards, Automationen, Skripte und das Energie-Dashboard auf die neuen Entitäten umstellen. Die Wärme fürs Energie-Dashboard liefert **Erzeugte Wärme** (kWh, `total_increasing`).
3. Betriebsstunden-Zählerstände einmalig vom Kesseldisplay übernehmen (Aktion `hargassner_hk.set_operating_hours`).
4. Die alte Integration zunächst nur **deaktivieren**. Beim Löschen geht deren Verlauf verloren, auch die bisherige Wärmemenge im Energie-Dashboard.

## Voraussetzungen

1. Der Kessel ist per LAN im Heimnetz und hat eine feste IP-Adresse (DHCP-Reservierung im Router).
2. **DAQ-Template: meist nicht nötig.** Die Bedeutung der Werte im Datenstrom hängt von Modell und Firmware ab. Für geprüfte Kessel bringt die Integration das Template mit und erkennt es automatisch, das Feld bleibt dann einfach leer. Mitgeliefert ist derzeit:
   - **Eco-HK, Firmware V30.0HAR.f** (mit und ohne Lagerbestandsberechnung des Kessels)

   Wird dein Kessel nicht erkannt, meldet die Einrichtung das, und du exportierst das Template selbst: **Einstellen → Setup → Dateimanager → DAQ**, neueste Datei, **Export** (ausführlich: [Kurzanleitung DAQ-Datei](https://github.com/MrBumbastik/hargassner-hk/blob/main/docs/DAQ-Datei.md)). Bitte schick es dann auch als Issue, damit es für alle mitgeliefert werden kann.

**Ändert sich der Datenstrom später** (Firmware-Update oder Einstellung am Kessel), passt sich die Integration nach etwa zwei Minuten selbst an, wenn ein mitgeliefertes Template passt und die automatische Erkennung aktiv ist. Sonst erscheint unter **Einstellungen → System → Reparaturen** ein Hinweis mit der erwarteten und empfangenen Wertanzahl und den nächsten Schritten.

Bei der Einrichtung liest die Integration eine Live-Zeile vom Kessel und prüft, ob das Template dazu passt.

## Installation

**HACS:** HACS → Integrationen → ⋮ → Benutzerdefinierte Repositories → dieses Repo als *Integration* hinzufügen → „Hargassner HK“ installieren → Home Assistant neu starten.

Die Installation über HACS ist optional.

**Manuell:** `custom_components/hargassner_hk/` nach `config/custom_components/` kopieren und Home Assistant neu starten.

Danach: Einstellungen → Geräte & Dienste → Integration hinzufügen → **Hargassner HK**. Die IP-Adresse ist Pflicht. E-Mail und Passwort des Hargassner-Kontos sind optional: Sind sie angegeben, wird die Cloud mit eingerichtet. Nachträglich geht das über ⋮ → **Neu konfigurieren** → **Hargassner-Cloud-Login**.

## Einstellungen (Optionen)

| Option | Standard | Bedeutung |
|---|---|---|
| Aktualisierungsintervall lokal | 10 s | Der Kessel sendet jede Sekunde. HA übernimmt nur alle *n* Sekunden einen Wert, damit die Datenbank nicht unnötig wächst. |
| Kanal für Kesselleistung | `Leistung` | Kanal in % der Nennleistung, Grundlage der Wärme- und Verbrauchsberechnung |
| Nennleistung | – | laut Typenschild. Wird aus dem Modellnamen übernommen (Cloud oder vollständig eingefügte DAQ-Datei), sonst fragt die Einrichtung danach. |
| Heizwert | 3,4 kWh/kg | Fichte W30. Faustwerte: W20 ≈ 4,0, W40 ≈ 2,8 |
| Schüttdichte | 210 kg/SRM | Fichte W30 ≈ 200–230, Buche ≈ 300–340 |
| Wirkungsgrad | 90 % | |
| Werte über die Cloud ändern erlauben | aus | Schreibschutz für alle Cloud-Steuerungen (nur mit Cloud-Login sichtbar) |

### So wird der Verbrauch berechnet

```
Wärme [kWh]  = ∫ Leistung [%] × Nennleistung [kW] dt
Hackgut [kg] = Wärme ÷ (Heizwert × Wirkungsgrad)
Hackgut [SRM] = kg ÷ Schüttdichte
```

Beim Hackgutkessel zählt die Leistung nur im Leistungsbrand oder solange Brennstoff gefördert wird: Im **Abbrand** meldet der Eco-HK „Leistung 100 %“, obwohl nichts mehr nachgefördert wird und das Rauchgas schon Luft ist.

**Lücken werden nachgetragen (ab 1.1.0):** Steht Home Assistant still oder ist die Verbindung unterbrochen, heizt der Kessel weiter. Danach liest die Integration am Einschub-Zähler des Kessels ab, wie lange in der Zwischenzeit gefördert wurde, und ergänzt Wärme, Verbrauch und Lagerstand. Das Verhältnis Wärme pro Einschubminute lernt sie im laufenden Betrieb (nötig sind 30 Einschubminuten). Im Energie-Dashboard erscheint die nachgetragene Wärme in der Stunde, in der die Verbindung zurückkommt. Zeiten vor dem Update auf 1.1.0 werden nicht nachgetragen; danach den Lagerstand einmal neu setzen.

Die Werte sind Schätzungen. **Kalibrieren:** Setze nach einer Lieferung den Lagerstand. Ist das Lager früher leer als berechnet, senke den Heizwert, ist es später leer, erhöhe ihn.

## Lagerstand pflegen

- Entität **Lagerstand** (SRM): direkt setzen, zum Beispiel nach dem Ausmessen.
- Aktion `hargassner_hk.refill`: addiert eine Lieferung.
- Aktion `hargassner_hk.set_storage`: setzt den Lagerstand absolut.

```yaml
action: hargassner_hk.refill
data:
  config_entry_id: <ID des Eintrags>
  amount: 30   # SRM
```

Beispiel-Automation für eine Warnung bei niedrigem Lager (die Entitäts-ID hängt von Gerätename und Sprache ab):

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.hargassner_eco_hk_reichweite_lager
    below: 14
actions:
  - action: notify.notify
    data:
      message: "Hackgut reicht noch etwa {{ states('sensor.hargassner_eco_hk_reichweite_lager') | int }} Tage."
```

## Entitäten

- **Sensoren:** alle Analogkanäle des Templates. Bekannte Kanäle (TK, TRG, O2, SZist, Leistung, Puffer, Vorläufe …) haben deutsche Namen. Motorströme und unbekannte Kanäle ohne °C-Einheit sind standardmäßig deaktiviert, du kannst sie bei Bedarf aktivieren.
- **Kesselzustand** mit dem Rohcode als Attribut. Beim Eco-HK laut Service-Handbuch: Aus (1), Zündung Start (3), Zündung (4), Leistungsbrand (5), Gluterhaltung (6), Abbrand (7), Entaschung (9), STB ausgelöst (10), Handbetrieb (11), Stückholz-Notbetrieb (12). 1, 3, 4 und 5 sind zusätzlich am Display bestätigt, 7 und 9 durch Mitschnitte. Andere Codes erscheinen als „Sonstiger Zustand“.
- **Brenner aktiv** (und Brenner-Betriebsstunden) folgt beim Hackgutkessel dem kesseleigenen Bit „Feuerung aktiv (F2)“, dazu Leistungsbrand oder Zündheizung.
- **Raumtemperatur** (Sensor je Heizkreis und Thermostat): Ohne Raumfühler sendet der Kessel fest 20,0 °C. Die Integration zeigt deshalb „unbekannt“, bis der Wert zum ersten Mal von 20,0 °C abweicht. Ab dann gilt der Fühler dauerhaft als vorhanden.
- **Betriebsstunden** je Komponente (Brenner, Zündung, Saugzug, Einschub, Austragungen, Roste, Putzmotor, Pumpen). Die Integration zählt sie selbst aus dem Datenstrom, denn der Kessel sendet dort nur den Zähler der Einschubschnecke mit. *Betriebsstunden …* zählen ab Installation und liefern Statistik pro Tag/Woche/Monat. *Zählerstand …* = Startwert + gezählte Stunden, zum Abgleich mit dem Kesseldisplay (Startwert einmalig per Aktion `hargassner_hk.set_operating_hours`). Zeiten, in denen Home Assistant stillsteht, fehlen in diesen Stunden. Ausnahme ist der Einschub, dort wird die Differenz exakt vom Kesselzähler übernommen.
- **Einschub-Zähler (Kessel):** der eigene Zähler des Kessels, ab 1.1.0 mit Statistik als steigender Zähler (Zuwachs pro Tag/Woche/Monat). Einzelne gestörte Zeilen werden ausgefiltert. Beim Update stellt HA die Statistik selbst um: Der Zuwachs zählt ab dem Update, die bisherigen Mittelwerte dieses Sensors erscheinen in Diagrammen nicht mehr.
- **Störung** als Text mit Code, dazu der Binärsensor *Störung aktiv*. Beim Eco-HK kommen die Texte aus der Meldungsliste des Service-Handbuchs (über 400 Codes, nur auf Deutsch). Ursache und Lösung stehen im Handbuch.
- **Binärsensoren:** Digitalkanäle wie Pumpen und Störmeldung, *Brenner aktiv*, lokale Verbindung und Cloud-Verbindung.
- **Mit Cloud:**
  - Climate pro Heizkreis
  - Number: Raumtemperatur Tag und Nacht, Raumtemperatur-Korrektur, Heizkurve (Radiator und Fußboden), Heizgrenzen, Warmwasser-Solltemperatur
  - Select: Kesselprogramm (Aus, Nur Warmwasser, Automatik, Abbrand) und Betriebsart pro Heizkreis
  - Buttons: Puffer zwangsladen, Warmwasser zwangsladen, Zirkulation einmalig
  - Unbekannte Cloud-Parameter werden deaktiviert angelegt.
  - Modell und Nennleistung werden aus der Cloud übernommen („Eco-HK 50“ → 50 kW).

## Was die Cloud liefert und was nicht

Geprüft an einem Eco-HK 50 mit Firmware V30.0HAR.f:

- Die Cloud aktualisiert nur alle **5 Minuten** und kennt rund 30 Messkanäle: Kessel, Rauchgas, O₂, Rücklauf, Puffer, Heizkreise und Warmwasser.
- **Keine Hackgut-Werte:** Saugzug, Einschub, Raumaustragung, Schieberost, Ascheaustragung und Motorströme gibt es nur im lokalen Datenstrom.
- Der Lagerstand (`fuel_stock`) ist beim Eco-HK leer, deshalb berechnet die Integration ihn selbst.
- Der Cloud-Wert `efficiency` ist trotz des Namens die **Kesselleistung in %**, nicht der Wirkungsgrad.
- Die vollständige Parameterliste und die Gerätefunktionen sind nur für Servicepartner freigegeben (HTTP 403 für Kundenkonten).

## Bekannte Grenzen / bitte melden

- **Eco-HK 50, V30.0HAR.f:** Der Datenstrom enthält bei dieser Firmware **3 Werte mehr**, als das DAQ-Template beschreibt. Die Integration erkennt das und korrigiert es automatisch. Bei anderen Modellen oder Firmwares kann eine ähnliche Abweichung auftreten. Dann meldet die Einrichtung „Template passt nicht“. Bitte als Issue melden, mit der Wertanzahl aus der Fehlermeldung.
- Auf Hackgutkesseln sind `Stb`, `NotAus` und die Sicherheitsschalter `SK_*` Ruhestromkontakte: Bit gesetzt heißt „alles in Ordnung“. Die Integration invertiert sie.

- Andere Hackgutkessel als der Eco-HK verwenden die Störungstexte der Pellet-Steuerung (Nano-PK), die nicht verifiziert sind. Unbekannte Zustände erscheinen als „Sonstiger Zustand“, unbekannte Störungen als „Störung &lt;Nr&gt;“, jeweils mit dem Code als Attribut. Bitte melde fehlende Codes.
- Die Kanalnamen im Eco-HK-Template können von den hier hinterlegten abweichen. Solche Kanäle erscheinen trotzdem, nur mit ihrem Template-Namen. Für die Ergänzung in `channels.py` helfen die **Diagnosedaten** (Gerät → ⋮ → Diagnose herunterladen); E-Mail und Passwort sind darin geschwärzt.
- Der Touch-Tronic erlaubt eventuell nur **eine** Telnet-Verbindung gleichzeitig. Andere Tools, die Port 23 nutzen, solange parallel nicht verwenden.

## Erprobung

Version 1.0 lief vor dem Release eine Woche (31.10.–6.11.2026) an einem Eco-HK 50 im Alltag:

- [x] **Kaltstart mitgeschnitten (31.10.2026):** Code 3 = „Zündung Start“, Code 4 = „Zündung“ (anfangs mit „Brennk. füllen“ am Display), Code 5 = „Leistungsbrand“, mit Displayfotos abgeglichen.
- [x] **Zustands- und Störungscodes aus dem Service-Handbuch übernommen** (v0.10.0). Im Betrieb kamen alle erwarteten Zustände vor: Entaschung → Zündung Start → Zündung → Leistungsbrand → Abbrand → Aus.
- [x] **Lokale Verbindung:** in der Woche keine einzige Unterbrechung, auch nicht über HA-Neustarts hinweg.
- [x] **Cloud:** Mehrere Ausfälle auf Hargassner-Seite (bis knapp 3 h) wurden ohne Eingriff überbrückt; Anmeldung und Token-Erneuerung liefen danach weiter.
- [x] **Hackgut-Bilanz:** 2–3 Brennerstunden und rund 75–110 kWh Wärme pro Tag, entsprechend etwa 30 kg Hackgut. Das passt zur Nennleistung von 50 kW.
- [x] Keine Fehler oder Warnungen der Integration im HA-Protokoll.

Noch offen, aber kein Hindernis für 1.0:

- [ ] **Bei der ersten echten Störung prüfen,** ob Code und Text mit dem Display übereinstimmen. Unbekannte Codes erscheinen als „Störung &lt;Nr&gt;“.
- [x] **Betriebsstunden-Zählerstände am 7.11.2026 mit dem Display abgeglichen.** Einschub (vom Kessel selbst) stimmte auf 0,1 h. Die übrigen lagen 0,2–7,7 h zu niedrig: Startwerte aus der DAQ-Datei, eine Nacht, in der Home Assistant selbst stillstand, und bis zu einer Minute pro HA-Neustart (behoben in 1.0.1).
- [ ] **Nach einer Woche erneut vergleichen,** ob „Betriebsstunden Heizung“ am Display genau dem Brenner-Zähler entspricht (z. B. ob der Kessel den Abbrand mitzählt).

Weitere geplante Verbesserungen stehen in der [Roadmap](https://github.com/MrBumbastik/hargassner-hk/blob/main/TODO.md).

## Mithelfen

Am meisten helfen Rückmeldungen von echten Anlagen. Bitte ein [Issue](https://github.com/MrBumbastik/hargassner-hk/issues) öffnen mit:
- Kesselmodell und Firmware-Version (steht am Touch-Tronic und in den Diagnosedaten),
- den **Diagnosedaten** (Gerät → ⋮ → Diagnose herunterladen). E-Mail und Passwort sind darin geschwärzt. Prüfe sie trotzdem vor dem Hochladen auf persönliche Angaben,
- gern dem `<DAQPRJ>`-Block deiner DAQ-Datei.

Auf der [Roadmap](https://github.com/MrBumbastik/hargassner-hk/blob/main/TODO.md) steht, was als Nächstes geplant ist.

Das Logo (Flamme über Hackschnitzeln) ist eigens für dieses Projekt entworfen und kein Hargassner-Markenzeichen. Die Quellen liegen in [`docs/logo/`](https://github.com/MrBumbastik/hargassner-hk/tree/main/docs/logo).

## Entwicklung

```bash
# Home Assistant 2026.12
pip install pytest-homeassistant==2026.12.4
# oder Home Assistant 2026.10
pip install pytest-homeassistant-custom-component==0.13.375 habluetooth==7.1.2

pytest
```

Die Tests simulieren den Kessel mit einem lokalen TCP-Server.

## Danksagung

Das Telnet-Protokoll und das DAQ-Template-Format sind dokumentiert in [TheRealKillaruna/nano_pk](https://github.com/TheRealKillaruna/nano_pk) (Apache-2.0). Den Cloud-API-Zugang hat [lithium73fr/hargassner-ha](https://github.com/lithium73fr/hargassner-ha) erarbeitet.

## Lizenz

[Apache-2.0](https://github.com/MrBumbastik/hargassner-hk/blob/main/LICENSE). Der Code ist ohne jede Gewährleistung, siehe Lizenztext.

---

# English

**Hargassner HK – Home Assistant integration for wood chip boilers** · [Deutsche Version](#deutsch)

> [!IMPORTANT]
> **Version 1.0: in daily use on one system since late October 2026. Please read this before you install it.**
>
> - **Vibecoded:** Most of the code was written by an AI (Claude), in dialogue with me. I have not checked it line by line. There are more than 150 automated tests and a CI (tests, hassfest, HACS validation).
> - **Tested on an Eco-HK 50, firmware V30.0HAR.f:** The local data stream and the cloud are in productive use there and have replaced the previous Hargassner integrations, including the dashboard and the energy dashboard. The readings were cross-checked against the Hargassner cloud. A write test via the cloud (changing the hot water target temperature and setting it back) was successful.
> - **Other models and firmware versions are untested.** Channel mapping, state codes and fault codes may differ there.
> - **The state and fault codes of the Eco-HK** come from Hargassner's Eco-HK 20-60 service manual; ignition start, ignition and full firing have also been confirmed on the display, burn-out and ash removal have been observed in operation. No real fault has occurred on the test system yet.
> - The cloud features can **write values to your boiler**, for example setpoints, operating modes and the boiler program. This is **locked by default** and has to be allowed explicitly in the options ("Allow changing values via the cloud"). You do so at your own responsibility.
>
> How the integration was tested and what is still open is described under [Field testing](#field-testing). Feedback from other systems is very welcome, especially diagnostics data and state codes together with the matching display text.

Unofficial integration for **Hargassner wood chip boilers (Eco-HK)** with Touch-Tronic control.

- **Read locally:** The boiler's data stream (LAN, telnet port 23) delivers all readings every second. This works without the cloud and without internet access.
- **Control via the cloud (optional):** Room setpoints, heating curve, heating limits and operating modes of the heating circuits are set through the Hargassner app account.
- **Wood chip balance:** Heat produced (for the energy dashboard), wood chip consumption in kg and SRM (loose cubic metres), storage level and range in days.

> ⚠️ Not supported by Hargassner. The cloud API was reconstructed from the app and can change at any time.

## Differences from the pellet integration `hargassner`

| | `hargassner` (cloud) | `hargassner_hk` |
|---|---|---|
| Data source | cloud only, polled every 60 s | local data stream + optional cloud |
| Values | around 15 widget values | all channels of the DAQ template (100+) |
| Specific to wood chips | – | induced draft fan, O₂, flue gas, motor currents (room discharge, ash discharge, sliding grate), fault texts |
| Consumption | storage level in kg (from the cloud) | heat in kWh, consumption in kg/SRM, storage level, range |
| Language | names fixed in French | German/English translations |
| Operating hours | – | per component, with statistics, can be matched to the display |
| Error handling | – | reconfiguration (local / cloud separately), reauthentication on a wrong password, diagnostics data |

Both integrations can run in parallel because they use different domains.

### Switching from another Hargassner integration

1. Set up `hargassner_hk` in addition and let both run in parallel for a few days.
2. Switch dashboards, automations, scripts and the energy dashboard to the new entities. The heat for the energy dashboard is provided by **Heat produced** (kWh, `total_increasing`).
3. Take over the operating hours counters from the boiler display once (action `hargassner_hk.set_operating_hours`).
4. At first, only **disable** the old integration. Deleting it loses its history, including the heat recorded so far in the energy dashboard.

## Requirements

1. The boiler is connected to your home network via LAN and has a fixed IP address (DHCP reservation in the router).
2. **DAQ template: usually not needed.** The meaning of the values in the data stream depends on the model and firmware. For verified boilers the integration ships the template and detects it automatically; in that case simply leave the field empty. Currently included:
   - **Eco-HK, firmware V30.0HAR.f** (with and without the boiler's own storage level calculation)

   If your boiler is not recognised, the setup tells you so and you export the template yourself: **Einstellen → Setup → Dateimanager → DAQ** (German menu names on the boiler display), newest file, **Export** (in detail, in German: [DAQ file quick guide](https://github.com/MrBumbastik/hargassner-hk/blob/main/docs/DAQ-Datei.md)). Please also send it as an issue so that it can be shipped for everyone.

**If the data stream changes later** (firmware update or a setting on the boiler), the integration adapts by itself after about two minutes, provided that a shipped template matches and automatic detection is active. Otherwise a notice appears under **Settings → System → Repairs** with the expected and received number of values and the next steps.

During setup the integration reads a live line from the boiler and checks whether the template matches it.

## Installing the integration

**HACS:** HACS → Integrations → ⋮ → Custom repositories → add this repo as an *Integration* → install "Hargassner HK" → restart Home Assistant.

Installing via HACS is optional.

**Manual:** Copy `custom_components/hargassner_hk/` to `config/custom_components/` and restart Home Assistant.

Then: Settings → Devices & services → Add integration → **Hargassner HK**. The IP address is required. Email and password of the Hargassner account are optional: if you enter them, the cloud is set up as well. You can do this later via ⋮ → **Reconfigure** → **Hargassner cloud login**.

## Settings (options)

| Option | Default | Meaning |
|---|---|---|
| Update interval (local) | 10 s | The boiler sends every second. HA only takes a value every *n* seconds so that the database does not grow unnecessarily. |
| Channel for burner output (%) | `Leistung` | Channel in % of the nominal power, basis of the heat and consumption calculation |
| Nominal boiler power | – | as stated on the type plate. Taken from the model name (cloud or a completely pasted DAQ file), otherwise the setup asks for it. |
| Calorific value of the wood chips | 3.4 kWh/kg | Spruce W30. Rules of thumb: W20 ≈ 4.0, W40 ≈ 2.8 |
| Bulk density | 210 kg/SRM | Spruce W30 ≈ 200–230, beech ≈ 300–340 |
| Boiler efficiency | 90 % | |
| Allow changing values via the cloud | off | Write protection for all cloud controls (only visible with a cloud login) |

### How consumption is calculated

```
Heat [kWh]       = ∫ output [%] × nominal power [kW] dt
Wood chips [kg]  = heat ÷ (calorific value × efficiency)
Wood chips [SRM] = kg ÷ bulk density
```

On a wood chip boiler the output only counts during full firing or while fuel is being fed: during **burn-out** the Eco-HK reports "output 100 %" although no more fuel is fed and the flue gas is already just air.

**Gaps are filled in (from 1.1.0):** If Home Assistant is down or the connection is interrupted, the boiler keeps heating. Afterwards the integration reads from the boiler's feed screw counter how long fuel was fed in the meantime and adds the heat, consumption and storage level accordingly. It learns the ratio of heat per feed minute during normal operation (30 feed minutes are needed). In the energy dashboard the added heat appears in the hour in which the connection comes back. Periods before the update to 1.1.0 are not filled in; set the storage level once after updating.

The values are estimates. **Calibration:** Set the storage level after a delivery. If the storage runs empty earlier than calculated, lower the calorific value; if it runs empty later, raise it.

## Maintaining the storage level

- Entity **Storage level** (SRM): set it directly, for example after measuring.
- Action `hargassner_hk.refill`: adds a delivery.
- Action `hargassner_hk.set_storage`: sets the storage level to an absolute value.

```yaml
action: hargassner_hk.refill
data:
  config_entry_id: <ID of the entry>
  amount: 30   # SRM
```

Example automation for a low storage warning (the entity ID depends on the device name and language):

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.hargassner_eco_hk_storage_range
    below: 14
actions:
  - action: notify.notify
    data:
      message: "Wood chips will last for about {{ states('sensor.hargassner_eco_hk_storage_range') | int }} more days."
```

## Entities

- **Sensors:** all analogue channels of the template. Known channels (TK, TRG, O2, SZist, Leistung, Puffer, Vorläufe …) have English names. Motor currents and unknown channels without a °C unit are disabled by default; you can enable them if needed.
- **Boiler state** with the raw code as an attribute. For the Eco-HK according to the service manual: Off (1), Ignition start (3), Ignition (4), Full firing (5), Ember preservation (6), Burn-out (7), Ash removal (9), Safety limiter tripped (10), Manual operation (11), Log wood emergency mode (12). 1, 3, 4 and 5 have also been confirmed on the display, 7 and 9 by recordings. Other codes appear as "Other".
- **Burner active** (and the burner operating hours) follows the boiler's own bit "Feuerung aktiv (F2)" (firing active) on wood chip boilers, plus full firing or the ignition heater.
- **Room temperature** (sensor per heating circuit and thermostat): Without a room sensor the boiler sends a fixed 20.0 °C. The integration therefore shows "unknown" until the value deviates from 20.0 °C for the first time. From then on the sensor is permanently treated as present.
- **Operating hours** per component (burner, ignition, induced draft fan, feed screw, discharges, grates, cleaning motor, pumps). The integration counts them itself from the data stream, because the boiler only includes the counter of the feed screw there. *Operating hours …* count from installation and provide statistics per day/week/month. *Counter …* = start value + counted hours, for matching with the boiler display (set the start value once with the action `hargassner_hk.set_operating_hours`). Periods in which Home Assistant is down are missing from these hours. The exception is the feed screw, where the difference is taken exactly from the boiler's counter.
- **Feed screw counter (boiler):** the boiler's own counter, from 1.1.0 with statistics as an increasing counter (growth per day/week/month). Individual corrupted lines are filtered out. HA converts the statistics itself during the update: growth counts from the update onwards, and the previous mean values of this sensor no longer appear in charts.
- **Fault** as text with code, plus the binary sensor *Fault active*. For the Eco-HK the texts come from the message list in the service manual (more than 400 codes, German only). Cause and solution are described in the manual.
- **Binary sensors:** digital channels such as pumps and the fault signal, *Burner active*, local connection and cloud connection.
- **With the cloud:**
  - Climate per heating circuit
  - Number: room temperature day and night, room temperature correction, heating curve (radiator and underfloor), heating limits, hot water target temperature
  - Select: boiler program (Off, Hot water only, Automatic, Stop firing) and operating mode per heating circuit
  - Buttons: Force buffer charging, Force hot water charging, One-time circulation
  - Unknown cloud parameters are created disabled.
  - Model and nominal power are taken from the cloud ("Eco-HK 50" → 50 kW).

## What the cloud provides and what it does not

Verified on an Eco-HK 50 with firmware V30.0HAR.f:

- The cloud only updates every **5 minutes** and knows around 30 measurement channels: boiler, flue gas, O₂, return, buffer, heating circuits and hot water.
- **No wood chip values:** Induced draft fan, feed screw, room discharge, sliding grate, ash discharge and motor currents are only available in the local data stream.
- The storage level (`fuel_stock`) is empty on the Eco-HK, so the integration calculates it itself.
- Despite its name, the cloud value `efficiency` is the **boiler output in %**, not the efficiency.
- The full parameter list and the device functions are only available to service partners (HTTP 403 for customer accounts).

## Known limitations / please report

- **Eco-HK 50, V30.0HAR.f:** With this firmware the data stream contains **3 more values** than the DAQ template describes. The integration detects this and corrects it automatically. A similar deviation can occur with other models or firmware versions. In that case the setup reports "The template does not match this firmware". Please report it as an issue, including the number of values from the error message.
- On wood chip boilers `Stb`, `NotAus` and the safety switches `SK_*` are normally closed contacts: a set bit means "everything is fine". The integration inverts them.

- Wood chip boilers other than the Eco-HK use the fault texts of the pellet control (Nano-PK), which are not verified. Unknown states appear as "Other", unknown faults as "Fault &lt;no.&gt;", each with the code as an attribute. Please report missing codes.
- The channel names in the Eco-HK template can differ from the ones stored here. Such channels still appear, just with their template name. The **diagnostics data** (device → ⋮ → Download diagnostics) helps to add them to `channels.py`; email and password are redacted in it.
- The Touch-Tronic may only allow **one** telnet connection at a time. Do not use other tools that use port 23 in parallel.

## Field testing

Before its release, version 1.0 ran in daily use on an Eco-HK 50 for one week (31 October to 6 November 2026):

- [x] **Cold start recorded (31 October 2026):** code 3 = "Zündung Start" (ignition start), code 4 = "Zündung" (ignition, initially with "Brennk. füllen" on the display), code 5 = "Leistungsbrand" (full firing), compared with photos of the display.
- [x] **State and fault codes taken over from the service manual** (v0.10.0). All expected states occurred in operation: Ash removal → Ignition start → Ignition → Full firing → Burn-out → Off.
- [x] **Local connection:** not a single interruption during the week, not even across HA restarts.
- [x] **Cloud:** Several outages on Hargassner's side (up to almost 3 h) were bridged without intervention; login and token renewal continued to work afterwards.
- [x] **Wood chip balance:** 2–3 burner hours and around 75–110 kWh of heat per day, corresponding to about 30 kg of wood chips. This fits the nominal power of 50 kW.
- [x] No errors or warnings from the integration in the HA log.

Still open, but no obstacle for 1.0:

- [ ] **When the first real fault occurs, check** whether code and text match the display. Unknown codes appear as "Fault &lt;no.&gt;".
- [x] **Operating hours counters compared with the display on 7 November 2026.** The feed screw (from the boiler itself) matched to within 0.1 h. The others were 0.2–7.7 h too low: start values from the DAQ file, one night in which Home Assistant itself was down, and up to one minute per HA restart (fixed in 1.0.1).
- [ ] **Compare again after one week** whether "Betriebsstunden Heizung" (heating operating hours) on the display corresponds exactly to the burner counter (e.g. whether the boiler includes burn-out).

Further planned improvements are listed in the [roadmap](https://github.com/MrBumbastik/hargassner-hk/blob/main/TODO.md) (in German).

## Contributing

Feedback from real systems helps the most. Please open an [issue](https://github.com/MrBumbastik/hargassner-hk/issues) with:
- the boiler model and firmware version (shown on the Touch-Tronic and in the diagnostics data),
- the **diagnostics data** (device → ⋮ → Download diagnostics). Email and password are redacted in it. Check it for personal information before uploading anyway,
- ideally the `<DAQPRJ>` block of your DAQ file.

The [roadmap](https://github.com/MrBumbastik/hargassner-hk/blob/main/TODO.md) shows what is planned next.

The logo (flame above wood chips) was designed specifically for this project and is not a Hargassner trademark. The sources are in [`docs/logo/`](https://github.com/MrBumbastik/hargassner-hk/tree/main/docs/logo).

## Development

```bash
# Home Assistant 2026.12
pip install pytest-homeassistant==2026.12.4
# or Home Assistant 2026.10
pip install pytest-homeassistant-custom-component==0.13.375 habluetooth==7.1.2

pytest
```

The tests simulate the boiler with a local TCP server.

## Acknowledgements

The telnet protocol and the DAQ template format are documented in [TheRealKillaruna/nano_pk](https://github.com/TheRealKillaruna/nano_pk) (Apache-2.0). Access to the cloud API was worked out by [lithium73fr/hargassner-ha](https://github.com/lithium73fr/hargassner-ha).

## License

[Apache-2.0](https://github.com/MrBumbastik/hargassner-hk/blob/main/LICENSE). The code comes without any warranty, see the license text.
