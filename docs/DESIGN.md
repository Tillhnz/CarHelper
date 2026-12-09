# CarHelper – Designkonzept

Dieses Dokument hält fest, *warum* CarHelper so aussieht und sich so verhält. Es ist die Grundlage für alle
weiteren Funktionen, besonders für die OBD-Anbindung.

## 1. Worum es geht

CarHelper ist das Bordbuch für die eigenen Autos: Was steht als Nächstes an, was kostet mich das Auto, und
was ist mit ihm passiert? Es läuft selbst gehostet neben BikeHelper im Homelab und gehört zur selben Familie.

**Für wen:** Leute mit ein bis drei Fahrzeugen, die ihre Daten selbst behalten wollen. Konkret gedacht ist es
für einen Haushalt, der gerade einen VW Sharan verkauft und einen Ford Nugget (Campervan) sucht. Daraus
folgen drei Anforderungen, die sonst leicht übersehen werden:

1. **Mehrere Fahrzeuge, aber eins im Vordergrund.** Das Cockpit zeigt immer ein Fahrzeug ganz, nicht drei halb.
2. **Ein Auto hat ein Ende.** Verkaufen ist ein eigener Vorgang: Die Fahrzeugakte fasst die ganze
   Wartungsgeschichte druckbar zusammen und überzeugt Käufer. Verkaufte Fahrzeuge bleiben lesbar im Archiv.
3. **Ein Camper ist zwei Fahrzeuge in einem.** Basisfahrzeug und Wohnaufbau haben getrennte Wartungen
   (Gasprüfung, Dichtigkeitsprüfung, Aufbaubatterie). Der Wartungsplan richtet sich nach der Bauform.

**Die Hauptaufgabe:** In fünf Sekunden sehen, was fällig ist – und in fünfzehn Sekunden an der Zapfsäule
einen Tankstopp erfassen.

## 2. Gestaltungsprinzipien

1. **Kilometer und Kalender sind eine Zeitachse.** Ein Ölwechsel „in 1.240 km“ hilft wenig, ein „voraussichtlich
   Mitte Februar“ schon. CarHelper rechnet aus der eigenen Fahrleistung jedes Kilometerziel in ein Datum um
   und sortiert alles nach diesem einen Datum. Wer beides hat (km *oder* Monate), bekommt das frühere.
2. **Der Kilometerstand pflegt sich selbst.** Jeder Eintrag mit Kilometerstand (Tanken, Werkstatt, Kosten,
   später OBD) aktualisiert ihn. Ein eigenes Formular „Kilometerstand“ gibt es nur für die Lücken dazwischen.
3. **Erfassen ist die wichtigste Geste.** Auf dem Handy liegt „Erfassen“ mittig in der unteren Leiste, mit
   dem zuletzt genutzten Fahrzeug vorausgewählt und dem heutigen Datum. Tanken ist die erste Wahl.
4. **Ehrliche Zahlen.** Wartungsintervalle sind Richtwerte und stehen auch so da. Fehlt etwas (Einbaudatum,
   Intervall), sagt die App das und bittet darum, statt etwas zu erfinden. Verbrauch wird nur von voll zu
   voll gerechnet; eine vergessene Tankung macht den Abschnitt ungültig, statt ihn zu verfälschen.
5. **Das Dringendste springt ins Auge.** Was jetzt fällig ist, bekommt im Cockpit eine eigene orange Kachel mit
   „Erledigt“-Knopf. Alles andere bleibt ruhig in weißen und schwarzen Kacheln.

## 3. Informationsarchitektur

```
Cockpit            Ein Fahrzeug: Kilometerstand, Als Nächstes, HU-Plakette, Verbrauch, Kosten, Reifen, OBD
Fahrzeuge          Liste (aktiv, Archiv) → Fahrzeugseite
  └ Fahrzeug       Wartung · Tanken · Kosten · Reifen · Fehlercodes · OBD · Daten
      └ Akte       Druckbare Fahrzeuggeschichte (für Verkauf, Werkstatt, Versicherung)
Logbuch            Alles chronologisch über alle Fahrzeuge, filterbar
Auswertung         Verbrauch, Kosten je Monat, Kosten je km, Fahrleistung
Einstellungen      Erinnerungen (ntfy), Darstellung, Konto, Datenexport
[Erfassen]         Tanken · Werkstatt/Wartung · Kosten · Kilometerstand · Fehlercode
```

Navigation: am Rechner Pillen oben mit Erfassen-Knopf rechts, auf dem Handy eine schwebende Leiste unten mit vier
Zielen und dem Erfassen-Knopf in der Mitte.

## 4. Die Bildschirme

### Cockpit

Ein Kachelraster (Bento) mit vier Spalten am Rechner und zwei auf dem Handy:

```
┌─────────────────────────────┬─────────────────────────────┐
│ Sharan  [HH-CH 212]  ◐Wechsel│ JETZT FÄLLIG (orange)        │
│                              │ Bremsflüssigkeit wechseln    │
│        (Silhouette)          │ [✓ Erledigt]                 │
│                              ├──────────────┬──────────────┤
│ 194.709 km                   │ Nächster     │ HU (27)       │
│ Stand vom … · ca. … km/Monat │ Service      │ März 2027     │
├──────────────┬───────────────┼──────────────┼──────────────┤
│ Verbrauch    │ Kosten/Monat  │ Batterie     │ Reifen       │
├──────────────┴───────────────┼──────────────┴──────────────┤
│ Als Nächstes (Liste)         │ Zuletzt (schwarz)            │
└──────────────────────────────┴──────────────────────────────┘
```

Die große schwarze Kachel ist das Auto selbst: Name, Kennzeichen, Strichzeichnung nach Bauform und der
Kilometerstand in großen Ziffern. Die orange Kachel ist die einzige laute Stelle der Seite; ist nichts fällig,
wird sie weiß und sagt „Alles im Plan“.

### Fahrzeugseite

Kopf mit Kennzeichen, Name und Kilometerstand. Darunter Reiter. „Wartung“ ist der Standardreiter: oben der
Plan (sortiert nach Dringlichkeit), darunter der Verlauf der Werkstattbesuche. Ein Werkstattbesuch kann
mehrere Planpunkte auf einmal erledigen („Inspektion mit Ölwechsel, Pollenfilter, Bremsflüssigkeit“).

### Erfassen

Ein Blatt (auf dem Handy von unten, am Rechner als Dialog) mit fünf Arten. Jede Art fragt nur ab, was sie
braucht; alles Weitere ist aufklappbar. Nach dem Speichern zeigt eine Meldung das Ergebnis, beim Tanken den
Verbrauch des Abschnitts („6,2 l/100 km seit dem letzten Volltanken“).

### Akte

Eine schlichte, druckfertige Seite: Stammdaten, Kilometerstand, Wartungsgeschichte mit Werkstatt und Kosten,
Reifen, Fehlercodes, Gesamtkosten. Im Browser „Drucken“ → als PDF sichern.

## 5. Designsystem „Bento“

Gewählt aus drei Richtungen (dunkles Infotainment, helle iPhone-Optik, Bento). Bento passt, weil ein Auto viele
gleichrangige Kennzahlen hat, die nebeneinander stehen wollen, und weil sich das Dringendste als eigene Kachel
herausheben lässt. CarHelper hat bewusst eine eigene Identität und kopiert BikeHelper nicht.

| Name | Hell | Dunkel | Rolle |
|---|---|---|---|
| Grund | `#E8EAED` | `#0B0C0E` | Seitenhintergrund |
| Kachel | `#FFFFFF` | `#17191D` | normale Kacheln, Listen, Formulare |
| Schwarz | `#121418` | `#24272D` | Fahrzeug, Verlauf, aktive Navigation |
| Signalorange | `#FF5B1F` | `#FF6526` | Erfassen, Speichern, die fällige Kachel |
| Grün / Gelb / Rot | `#1F9D5B` / `#A66F00` / `#DC3328` | aufgehellt | nur Zustände, immer mit Text |
| Diagramm | `#F2611F`, `#3B6FE0`, `#16A394` | gleich | Tanken, Werkstatt, Sonstiges (geprüft auf Farbsehschwächen) |

**Schrift.** Space Grotesk (700) für Zahlen und Überschriften: Kilometerstände, Beträge und Verbrauch sind die
Hauptdarsteller und dürfen groß und eigen sein. Inter für alles Lesbare. Zahlen stehen in Tabellenziffern.

**Form.** Kacheln mit 26 px Rundung auf grauem Grund, keine Rahmen, keine Schatten. Navigation als Pillen oben,
auf dem Handy als schwebende schwarze Leiste mit orangem Erfassen-Knopf in der Mitte. Kennzeichen als kleine
Marke, die HU als Kreis in der echten Plakettenfarbe (2025 orange, 2026 blau, 2027 gelb, 2028 braun, 2029 rosa,
2030 grün). Fahrzeuge erscheinen als Strichzeichnung je Bauform (Van, Camper mit Aufstelldach, Pkw, SUV).

**Bewegung.** Nur als Antwort: Das Erfassen-Blatt fährt hoch, Kacheln heben sich beim Zeigen leicht an.
„Bewegung reduzieren“ schaltet beides ab.

## 6. OBD: Architektur und Fahrplan

Der vorhandene Carly-Adapter ist an die Carly-App gebunden und lässt sich nicht von fremder Software lesen.
Für die Anbindung braucht es einen offenen Adapter. CarHelper ist darauf vorbereitet, ohne sich auf ein
Gerät festzulegen.

```
WiCAN Pro ──HTTPS POST (Bearer-Token)──┐
eigenes Skript / Freematics ─JSON──────┼──► /api/obd/ingest ──► Normalisieren ──► Messpunkte
Home Assistant (Automation) ─JSON──────┘                                  │
                                                       ┌──────────────────┼────────────────────┐
                                                       ▼                  ▼                    ▼
                                               Live-Werte im      Fahrten erkennen      Kilometerstand
                                               Cockpit            (Lücke > 5 min =      fortschreiben,
                                               (Batterie, Temp.)  neue Fahrt)           Warnungen (12 V)
```

- **Ein Schlüssel pro Fahrzeug.** Auf der Fahrzeugseite unter „OBD“ erzeugen; er wird nur einmal angezeigt
  und nur als SHA-256-Wert gespeichert.
- **Formate.** Der WiCAN Pro schickt mit der HTTPS-Destination ein JSON mit `autopid_data`. Ebenso
  angenommen werden `{"ts": …, "values": {…}}` und flache Objekte mit Zahlen, auch als Liste.
- **Normalisieren.** Bekannte Namen (Geschwindigkeit, Drehzahl, Kühlmittel, Batteriespannung,
  Kilometerstand, Tankfüllung, Position) werden auf feste Felder abgebildet, egal wie das Gerät sie nennt.
  Unbekannte Zahlenwerte bleiben unter ihrem Namen erhalten.
- **Fahrten.** Läuft der Motor (Drehzahl oder Geschwindigkeit > 0) und liegt der letzte Messpunkt weniger als
  5 Minuten zurück, verlängert sich die laufende Fahrt, sonst beginnt eine neue. Strecke aus dem
  Kilometerstand, sonst aus der Geschwindigkeit integriert.
- **Batteriewächter.** Steht das Fahrzeug und fällt die Bordspannung unter 12,2 V (bald) bzw. 11,9 V (kritisch),
  warnt das Cockpit und auf Wunsch ntfy. Wichtig für den Camper, der wochenlang steht.

**Stufen**

1. *Jetzt:* Ingest, Live-Werte, Fahrtenerkennung, Batteriewächter, Kilometerstand aus OBD.
2. *Als Nächstes:* Fahrten einem Zweck zuordnen (privat, beruflich, Arbeitsweg) und als Fahrtenbuch
   ausgeben. Fürs Finanzamt muss ein Fahrtenbuch zeitnah, vollständig und nachträglich nicht unbemerkt
   änderbar sein; das erfordert eine Änderungshistorie und ist bewusst ein eigener Schritt.
3. *Später:* Fehlercodes direkt aus dem Adapter (Mode 03), Verbrauch aus MAF/Kraftstoffrate, Karten der Fahrten.

## 7. Automatisierung und der Eingang

Ziel: Der Mensch tippt nur noch, was keine Maschine wissen kann. Alles Erkannte läuft durch eine Stelle, den
**Eingang**. Ein Vorschlag nennt seine Quelle (Paperless, OBD, Home Assistant, Scan), zeigt die erkannten Werte und
sagt ehrlich, was fehlt oder geschätzt ist.

- **Selbst übernehmen nur, was eindeutig ist:** Fahrzeug sicher zugeordnet, Pflichtwerte vollständig, nichts geschätzt.
  Dann speichert CarHelper und meldet es per ntfy. Der Eintrag bleibt normal bearbeitbar.
- **Zusammenführen statt doppeln:** Beleg und Tankereignis desselben Tages werden ein Eintrag. Wiederkehrende
  Kosten und die spätere Rechnung ebenso. Schon selbst Erfasstes wird nur verknüpft.
- **Eine Lücke, ein Knopf:** Fehlt genau ein Wert, heißt der Knopf so („Kilometerstand ergänzen“) und öffnet das
  vorausgefüllte Formular.
- **Sichtbar, aber leise:** Offene Vorschläge stehen als Zähler in der Navigation und als Kachel über dem Cockpit.

Home Assistant ist bewusst die Sammelstelle für Fahrzeugdaten: Was HA schon kennt (WiCAN, FordPass, die
Handy-App), muss CarHelper nicht selbst anbinden.

## 8. Modelldatenbank und Diagnose-Berichte

Die Modelldatenbank (`backend/app/modeldb.py`) trennt vier Dinge, weil sie sich unabhängig ändern:
**Motorfamilien** (Steuertrieb und Riemen-Intervall, erkannt am Motorkennbuchstaben), **Getriebe** (DSG nass/
trocken, Wandler), **Servicearten** (fest, LongLife, ASSYST, Ford nach Baujahr) und **Baureihen**, die darauf
verweisen. Camper-Ausbauten (California, Nugget, Marco Polo, Ducato-Wohnmobile) erben von ihrer Basis und
setzen nur die Bauform. Ein Vorschlag ändert nie still einen bestehenden Plan: Der Vergleich zeigt jede
Abweichung, übernommen wird nur, was angehakt ist, und Erledigt-Einträge, Startpunkte und feste Termine bleiben.
Steuerkette oder Zahnräder blenden den Zahnriemen aus, statt ihn zu löschen.

Grundsatz für die Daten: lieber eine Lücke als eine erfundene Zahl. Ein zu langes Zahnriemen-Intervall kostet
den Motor, deshalb steht bei unsicheren Motoren kein Wert, sondern ein Hinweis.

Diagnose-Berichte (`integrations/carly.py`) werden nicht nach festem Layout gelesen, weil sich Carlys Export mit
jeder Version ändert. Der Parser sucht OBD-, VAG- und Hex-Codes, merkt sich die letzte Steuergeräte-Überschrift,
liest Status, Kilometerstand (auch Meilen), Datum und FIN. PDFs ohne Textebene gehen durch die Texterkennung.

## 9. Bewusst noch nicht drin

Gruppen, Einladungen, Mehrsprachigkeit, Belege direkt in CarHelper speichern (sie bleiben in Paperless und
werden verlinkt).
