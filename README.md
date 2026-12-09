# CarHelper

Das Bordbuch für die eigenen Autos, selbst gehostet: Was steht als Nächstes an, was kostet das Auto, und was ist
mit ihm passiert? Der Bruder von [BikeHelper](https://github.com/Tillhnz/Bikehelper), mit demselben Unterbau
(FastAPI, PostgreSQL, React, Docker, Proxmox-LXC) und einer eigenen, autospezifischen Oberfläche.

Warum es so aussieht, wie es aussieht, steht in [docs/DESIGN.md](docs/DESIGN.md).

![Cockpit](docs/screenshots/cockpit-hell.png)

<img src="docs/screenshots/erfassen-handy.png" alt="Erfassen auf dem Handy" width="300"> <img src="docs/screenshots/cockpit-dunkel.png" alt="Cockpit dunkel" width="520">

*Die Bilder zeigen erfundene Beispieldaten.*

## Was es kann

- **Cockpit:** Kilometerstand, „Als Nächstes“ (nach Dringlichkeit sortiert), HU-Plakette in ihrer echten
  Jahresfarbe, Verbrauch, Kosten, Reifen und OBD-Zustand für das gewählte Fahrzeug.
- **Wartungsplan, der zum Auto passt:** Beim Anlegen entsteht ein Plan nach Antrieb, Getriebe und Bauform –
  Diesel bekommt Kraftstofffilter, Automatik das Getriebeöl, ein Camper Gasprüfung, Dichtigkeitsprüfung,
  Frischwasser und Aufbaubatterie. Jeder Punkt hat ein Intervall nach km und/oder Monaten.
- **Modelldatenbank:** Für über 30 Baureihen (VW T4, T5, T6, T6.1 und California, Sharan 7M und 7N, Golf,
  Passat, Touran, Tiguan, Caddy, Skoda, Seat, Ford Transit Custom und Nugget, Mercedes Vito/V-Klasse, Marco Polo
  und Sprinter, Fiat Ducato und Wohnmobile darauf, Citroën Jumper, Peugeot Boxer, Renault Trafic, Opel Vivaro)
  schlägt CarHelper Zahnriemen, Ölwechsel, Inspektion, DSG-Öl und Haldex passend zu Motor, Getriebe und
  Serviceart vor. Das Modell wird aus Marke, Modell und Motorkennbuchstabe erkannt. Bei bestehenden Fahrzeugen
  zeigt „Intervalle fürs Modell“ die Unterschiede, und du übernimmst nur, was du willst.
- **Kilometer werden zu Daten:** Aus der eigenen Fahrleistung rechnet CarHelper jedes km-Ziel in ein
  voraussichtliches Datum um („~ Mitte Februar“). Bald fällig heißt: voraussichtlich innerhalb von 30 Tagen
  (Fristen: 6 Wochen).
- **Werkstatt-Einträge** haken einen oder mehrere Planpunkte auf einmal ab, mit Kosten, Werkstatt und Link zum
  Beleg (z. B. in Paperless-ngx).
- **Tanken** mit Verbrauch von voll zu voll. Eine vergessene Tankung markierst du, dann zählt der Abschnitt nicht,
  statt den Schnitt zu verfälschen.
- **Kosten** nach Art, je Monat und je Kilometer; Tanken und Werkstatt zählen automatisch mit.
- **Fahrten:** Karten-Heatmap, wo du unterwegs warst, und Kalender-Heatmap mit den Kilometern je Tag (ohne
  Fahrtaufzeichnung aus den Kilometerständen geschätzt).
- **Fahrtenbuch:** Fahrten aus OBD oder Home Assistant entstehen von selbst, mit Uhrzeiten, km-Ständen, Strecke und
  Start und Ziel. Eigene Orte (Zuhause, Büro …) benennen Start und Ziel und schlagen den Zweck vor, auf Wunsch
  ermittelt OpenStreetMap die Adresse. Zweck mit einem Tipp (Beruflich, Arbeitsweg, Privat), Reisezweck,
  besuchte Firma, Fahrer, Fahrten zusammenlegen, Fahrten von Hand eintragen, Summen nach Zweck, CSV-Export.
  Spätere Änderungen werden protokolliert und im Export ausgewiesen. Eine zertifizierte Lösung fürs Finanzamt
  ist das nicht.
- **Fahrzeugsymbol** frei wählbar: Limousine, Kombi, Kleinwagen, Sportwagen, SUV, Van, Transporter, Camper.
- **Reifensätze** mit Montagezeiten (Kilometer je Satz), Profiltiefe, DOT-Alter und Saisonhinweis.
- **Fehlercodes** aus Carly oder der Werkstatt, allgemeine OBD-Codes werden gedeutet. Einen **Carly-Bericht**
  (PDF, Bildschirmfoto oder Text) lädst du unter Fehlercodes hoch: CarHelper liest Codes, Steuergerät, Status,
  Kilometerstand und Datum, du hakst ab, was übernommen wird. Im Paperless-Tag landet er automatisch im Eingang.
- **Fahrzeugakte:** druckfertige Geschichte mit Wartung, Reifen, Fehlercodes und Kosten – fürs Verkaufen.
- **Logbuch** über alle Fahrzeuge, **Auswertung** mit Kosten je Monat, Verbrauch und Fahrleistung.
- **Erinnerungen** per ntfy, einmal am Tag, jeder Punkt nur einmal je Stufe.
- **OBD-Anbindung** (siehe unten): Live-Werte, Fahrten, Kilometerstand, Batteriewächter.
- **Mehrere Nutzer:** Jedes Konto hat eigene Fahrzeuge. Fahrzeuge lassen sich mit anderen Konten teilen
  („Darf eintragen“ oder „Nur ansehen“); löschen, teilen und den OBD-Adapter verwalten nur, wer es angelegt hat.
  Admins laden per Einladungslink ein (auf Wunsch gleich mit geteiltem Fahrzeug), sperren Konten, vergeben
  Admin-Rechte und erzeugen Links zum Passwort-Zurücksetzen. Der Name des Kontos erscheint als Fahrer im
  Fahrtenbuch.
- Mehrere Fahrzeuge, verkaufte wandern ins Archiv. Hell und dunkel. Installierbar als App (PWA).

Der Kilometerstand braucht keine eigene Pflege: Jeder Eintrag mit Kilometerstand (Tanken, Werkstatt, Kosten,
Reifenwechsel, OBD) hält ihn aktuell.

## Automatisierung: so wenig wie möglich eintippen

CarHelper sammelt, was es aus anderen Quellen erkennt, im **Eingang**. Eindeutige Einträge übernimmt es selbst
und meldet sie per ntfy (abschaltbar unter Einstellungen → Verbindungen), alles andere wartet auf einen Tipp.

| Quelle | Was automatisch kommt | Einrichten |
|---|---|---|
| **Paperless-ngx** | Diagnose-Berichte (Carly) → Fehlercodes und km-Stand. Tankquittungen → Tankung (Liter, Betrag, Datum, Tankstelle). Werkstattrechnungen → Wartung mit erkannten Planpunkten (Öl, Filter, Bremsflüssigkeit …) und km-Stand. HU-Bericht → nächste HU. Versicherung und Kfz-Steuer → Kosten plus jährliche Wiederholung. Fahrzeugschein → Stammdaten. | Einstellungen → Verbindungen: Adresse, API-Token, Tag (Standard „Auto“). Optional ein Paperless-Arbeitsablauf „Dokument hinzugefügt“ → Webhook an die angezeigte Adresse, sonst wird alle 10 Minuten abgeholt. |
| **OBD-Adapter** | Kilometerstand, Fahrten, Batterie. Springt der Tankfüllstand um mindestens 15 Prozentpunkte, entsteht eine Tankung mit geschätzter Menge (Tankinhalt × Anstieg). | Fahrzeug → OBD → Schlüssel erzeugen. Tankinhalt in den Fahrzeugdaten eintragen. |
| **Home Assistant** | Dieselben Werte aus beliebigen HA-Entitäten: WiCAN-Sensoren, FordPass/FordConnect (Nugget), „Android Auto verbunden“ und Standort aus der HA-App für Fahrten. | Einstellungen → Verbindungen: Adresse und langlebiges Token. Dann Fahrzeug → OBD → Entitäten zuordnen. Abfrage jede Minute. |
| **Tankerkönig** | Tankstelle und Literpreis am Standort, wenn eine Tankung erkannt wird. | Kostenloser API-Schlüssel von tankerkoenig.de unter Einstellungen → Verbindungen. |
| **Fahrzeugschein-Foto** | Kennzeichen, FIN, Erstzulassung, Marke, Antrieb, Leistung, Bauform. | Knopf „Fahrzeugschein scannen“ beim Anlegen oder unter Daten. Texterkennung (Tesseract) ist im Container enthalten. |
| **Wiederkehrende Kosten** | Versicherung, Steuer, Stellplatz am Stichtag gebucht. Kommt die Rechnung später über Paperless, wird nur der Betrag angepasst. | Fahrzeug → Kosten → Wiederkehrend. |

**Wann wird automatisch übernommen?** Wenn das Fahrzeug eindeutig ist (Kennzeichen oder FIN im Beleg, oder nur
ein Fahrzeug aktiv) und alle Pflichtwerte da sind. Typischer Fall: Tankquittung aus Paperless plus Tankereignis
vom Adapter am selben Tag. CarHelper führt beides zusammen: Liter und Betrag vom Beleg, Kilometerstand vom
Adapter. Geschätzte Mengen aus dem Füllstand werden nie ohne Beleg übernommen. Hast du die Tankung schon selbst
erfasst, verknüpft CarHelper den Beleg nur.

Belege lesen ist Texterkennung: Bei ungewöhnlichen Quittungen kann ein Wert fehlen. Dann steht im Eingang, was
fehlt, und ein Tipp öffnet das vorausgefüllte Formular.

## OBD

Der Carly Universal Adapter ist an die Carly-App gebunden und lässt sich nicht von fremder Software lesen.
CarHelper nimmt deshalb Daten von offenen Adaptern an, ohne sich auf ein Gerät festzulegen.

1. Fahrzeug öffnen → Reiter „OBD“ → „Schlüssel erzeugen“. Der Schlüssel erscheint nur einmal.
2. Den Adapter an `https://<deine-adresse>/api/obd/ingest` senden lassen, mit dem Schlüssel als Bearer-Token
   (alternativ Kopfzeile `X-Device-Token` oder `?token=`).

**WiCAN Pro:** CAN-Modus AutoPID, im Reiter „Automate“ Grouping einschalten, ein HTTPS-Ziel mit Bearer-Token
anlegen, Cycle 5000–10000 ms. Der WiCAN schickt `{"autopid_data": {…}}`.

**Andere Quellen** (eigenes Skript, Home-Assistant-Automation) schicken eins dieser Formate, einzeln oder als Liste:

```json
{"ts": "2026-12-07T08:00:00Z", "values": {"SPEED": 52, "ENGINE_RPM": 1800, "BATTERY_VOLTAGE": 14.1, "ODOMETER": 201000}}
{"speed": 52, "rpm": 1800, "battery_v": 14.1}
```

Übliche Namen für Geschwindigkeit, Drehzahl, Kühlmitteltemperatur, Bordspannung, Kilometerstand, Tankfüllung,
Außentemperatur und Position werden erkannt, egal in welcher Schreibweise (`obd.py`, `ALIASES`). Andere
Zahlenwerte bleiben unter ihrem Namen erhalten.

- **Fahrten:** Motor läuft (Drehzahl oder Tempo > 0) und der letzte Messpunkt ist weniger als 5 Minuten alt →
  die Fahrt geht weiter, sonst beginnt eine neue. Strecke aus dem Kilometerstand, sonst aus dem Tempo.
  Jeder Fahrt lässt sich ein Zweck geben (privat, beruflich, Arbeitsweg).
- **Kilometerstand:** Liefert der Adapter ihn, wird er einmal am Tag übernommen.
- **Batteriewächter:** Steht das Auto und fällt die Ruhespannung unter 12,2 V (schwach) oder 11,9 V (fast leer),
  zeigt das Cockpit eine Warnung und ntfy meldet es einmal.
- Einzelne Messpunkte bleiben 90 Tage (`OBD_RETENTION_DAYS`), Fahrten dauerhaft.

Ein Fahrtenbuch fürs Finanzamt ist das noch nicht: Dafür muss es zeitnah, vollständig und gegen unbemerkte
Änderungen geschützt sein. Das ist der nächste Schritt (siehe DESIGN.md).

## Wartungsplan: Richtwerte

| Punkt | Intervall | gilt für |
|---|---|---|
| Hauptuntersuchung | 24 Monate (Termin von der Plakette) | alle |
| Versicherung prüfen | jährlich | alle |
| Ölwechsel mit Filter | 15.000 km oder 12 Monate | Verbrenner |
| Inspektion | 30.000 km oder 24 Monate | alle |
| Bremsflüssigkeit | 24 Monate | alle |
| Bremsen prüfen | 20.000 km oder 12 Monate | alle |
| Innenraumfilter | 15.000 km oder 12 Monate | alle |
| Luftfilter | 60.000 km oder 4 Jahre | Verbrenner |
| Kraftstofffilter | 60.000 km oder 4 Jahre | Diesel |
| Zündkerzen | 60.000 km oder 4 Jahre | Benzin, Hybrid, Gas |
| Zahnriemen mit Wasserpumpe | laut Serviceplan eintragen | Verbrenner |
| Getriebeöl Automatik | 60.000 km | Automatik |
| Kühlmittel, Starterbatterie, Wischer | jährlich | alle |
| Klimaservice | 24 Monate | alle |
| Gasprüfung (G 607) | 24 Monate | Camper |
| Dichtigkeitsprüfung Wohnaufbau, Frischwasser, Aufbaubatterie | jährlich | Camper |

Das sind Richtwerte für ältere und mittelalte Pkw. Mit einem Modell aus der Datenbank werden sie genauer, zum
Beispiel:

| Modell und Motor | Zahnriemen | Service |
|---|---|---|
| VW T4 2.5 TDI | 120.000 km, Einspritzpumpen-Riemen mit | 15.000 km/1 Jahr, LongLife 30.000 km/2 Jahre |
| VW T5 2.5 TDI (AXD, AXE, BNZ, BPC) | keiner (Zahnräder) | wie T4; 2.0 TDI mit LongLife bis 40.000 km |
| VW T5, T6 2.0 TDI | 210.000 km | DSG DQ500: Öl alle 60.000 km |
| VW Sharan 7N 2.0 TDI | 210.000 km | DSG DQ250: Öl alle 60.000 km |
| Ford Transit Custom / Nugget 2.0 EcoBlue | 6 Jahre oder 160.000 km (im Öl laufend, 2024 von Ford verkürzt) | 2 Jahre oder 40.000 km, Baujahre 08/2018–06/2021 dazu jährlich |
| Ford Transit Custom 2.2 TDCi | keiner (Kette) | jährlich oder 25.000 km |
| Fiat Ducato 2.3 Multijet | 5 Jahre oder 120.000 km | laut Serviceheft |
| Mercedes Vito/V-Klasse W447 | keiner (Kette) | ASSYST, höchstens 2 Jahre oder 40.000 km |

Wo die Quellen sich widersprechen oder nichts Belastbares vorliegt, steht kein Wert, sondern der Hinweis, im
Serviceheft nachzusehen. Maßgeblich bleibt der Serviceplan des Herstellers. Jeder Wert lässt sich am Planpunkt
ändern. Die HU-Plakettenfarben folgen dem
Sechs-Jahres-Zyklus (2025 orange, 2026 blau, 2027 gelb, 2028 braun, 2029 rosa, 2030 grün).

## Installation

### Proxmox: als LXC-Container (ein Befehl)

Auf dem Proxmox-Host als root:

```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/Tillhnz/CarHelper/main/proxmox/carhelper-lxc.sh)"
```

Legt einen Debian-12-Container mit Docker an und installiert CarHelper darin. Optionen wie `CT_ID`, `CT_RAM`,
`CT_IP` stehen am Anfang des Skripts.

### Auf einem Server mit Docker

```bash
curl -fsSL https://raw.githubusercontent.com/Tillhnz/CarHelper/main/install.sh | bash
```

### Updates

Wie bei BikeHelper aus der App heraus: **Einstellungen → Server → Updates** zeigt die installierte Version, sucht auf
GitHub nach neuen und spielt sie per Knopf ein. Vorher wird die Datenbank gesichert; startet die neue Version
nicht, geht CarHelper selbst zur alten zurück. Liegt eine neue Version bereit, erscheint für Administratoren unten
rechts ein Hinweis, und mit ntfy-Thema kommt eine Push-Nachricht (alle 6 Stunden geprüft, Sicherheitsupdates
gekennzeichnet). Den Hinweis schaltet `UPDATE_NOTIFY=false` ab.

Das erledigt ein kleiner Update-Dienst (Container `updater`) ohne eigenen Port, den nur das Backend mit Token
erreicht. Er darf Docker steuern; wer das nicht möchte, entfernt den Block in `docker-compose.yml` und nutzt
`./install.sh update`.

**Bestehende Installation:** Der Update-Dienst kommt mit diesem Update dazu. Einmalig im Terminal
`./install.sh update` ausführen (beim Proxmox-Container: `pct exec <ID> -- bash -c 'cd ~/CarHelper && ./install.sh update'`),
danach geht es per Knopf.

Danach im Ordner `~/CarHelper`:

| Befehl | Wirkung |
|---|---|
| `./install.sh update` | neueste Version holen und neu starten (sonst: Einstellungen → Updates) |
| `./install.sh url https://car.example.de` | öffentliche Adresse setzen |
| `./install.sh unlock` / `lock` | weitere Konten erlauben / sperren |
| `./install.sh backup` / `restore <datei>` | Datenbank sichern / zurückspielen |
| `./install.sh backup-dir /mnt/nas/carhelper` | Sicherungen auf eine Freigabe legen |
| `./install.sh backup-key` | Sicherungen mit age verschlüsseln |
| `./install.sh logs` | Protokolle |

### Karten

Die Karte lädt ihre Kacheln vom Kartendienst CARTO (Daten von OpenStreetMap) direkt in den Browser. Die
Standortpunkte selbst bleiben auf deinem Server. Adressen für das Fahrtenbuch holt der Server nur, wenn du es
unter Fahrten → Orte einschaltest (Nominatim, höchstens eine Anfrage pro Sekunde).

### Reverse Proxy (Nginx Proxy Manager)

Proxy Host auf die Container-Adresse, Port 8080, SSL an. Danach `./install.sh url https://…` ausführen, damit die
OBD-Seite die richtige Adresse für den Adapter anzeigt.

### In Home Assistant einbetten

`FRAME_ANCESTORS` in der `.env` auf die Adressen setzen, unter denen du Home Assistant öffnest, dann
`./install.sh update`. Ohne Eintrag verbietet CarHelper das Einbetten.

## Entwicklung

```bash
# Backend
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
uvicorn app.main:app --reload          # SQLite, ohne weitere Einrichtung
pytest -q

# Frontend (leitet /api an localhost:8000 weiter)
cd frontend && npm install && npm run dev
```

## Struktur

```
backend/app/
  models.py      Datenmodell: Fahrzeug, Planpunkt, Werkstatt, Tanken, Kosten, Reifen, Fehlercodes, OBD
  services.py    Rechenlogik: Kilometerstand, Fahrleistung, Fälligkeiten, Verbrauch, Kosten, Reifen
  catalog.py     Standard-Wartungsplan, Kostenarten, Fehlercode-Deutung
  obd.py         OBD-Formate, Normalisierung, Fahrtenerkennung, Batterie
  notify.py      Erinnerungen per ntfy
  routers/       API
frontend/src/
  pages/         Cockpit, Fahrzeuge, Fahrzeugseite, Akte, Logbuch, Auswertung, Einstellungen
  components/    Erfassen-Blatt, Formulare, Diagramme, Kennzeichen, Plakette
docs/DESIGN.md   Designkonzept
```
