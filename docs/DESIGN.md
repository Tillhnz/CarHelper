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
5. **Die Sprache der Straße.** Fahrzeuge erkennt man an ihrem Kennzeichen, die HU an ihrer Plakette. Beides
   erscheint so, wie man es vom Auto kennt. Sonst bleibt die Oberfläche ruhig.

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

Navigation: am Rechner eine Seitenleiste (wie BikeHelper), auf dem Handy eine untere Leiste mit vier Zielen
und dem Erfassen-Knopf in der Mitte.

## 4. Die Bildschirme

### Cockpit

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [HH·TH 212]  VW Sharan 2.0 TDI                     Fahrzeug wechseln ▾  │
│ 214.380 km   Stand von heute · ca. 48 km am Tag                          │
├──────────────────────────────────────────┬───────────────────────────────┤
│ Als Nächstes                             │  ( HU-Plakette )  HU März 2027 │
│ ● Ölwechsel     in 1.240 km · ~Mitte Feb │  noch 15 Monate                │
│ ● Bremsflüssigkeit   fällig seit 3 Wo.   ├───────────────────────────────┤
│ ● Zahnriemen    Intervall eintragen      │  Verbrauch  6,4 l/100 km       │
│ alle Wartungen                           │  Kosten     0,27 €/km          │
│                                          │  Reifen     Winter, 4,8 mm     │
│                                          │  OBD        nicht verbunden    │
└──────────────────────────────────────────┴───────────────────────────────┘
```

Die linke Spalte beantwortet „Was muss ich tun?“, die rechte „Wie steht das Auto da?“. Fällige Punkte
lassen sich direkt abhaken („Erledigt“ öffnet den Werkstatt-Eintrag mit diesem Punkt vorausgewählt).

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

## 5. Designsystem

**Farbe.** Zwei Untergründe aus der Welt des Autos, eine Handlungsfarbe, drei Zustandsfarben.

| Name | Hell | Dunkel | Rolle |
|---|---|---|---|
| Schein | `#E8ECE6` | – | Hintergrund hell: das blasse Graugrün des Fahrzeugscheins |
| Asphalt | – | `#161B1E` | Hintergrund dunkel |
| Tinte | `#1A2326` | `#E4E9E6` | Text |
| Europablau | `#1D44B0` | `#86A6FF` | Handlungen, Links, Auswahl (vom Euroband des Kennzeichens) |
| Grün / Gelb / Rot | `#2F7F52` / `#B88308` / `#C2362D` | aufgehellt | Zustand: in Ordnung / bald / fällig |

Blau heißt „hier kannst du etwas tun“, Grün/Gelb/Rot heißt „so steht es“. Die beiden Rollen mischen sich nie.
Die HU-Plakette nutzt ihre echten Jahresfarben (2025 orange, 2026 blau, 2027 gelb, 2028 braun, 2029 rosa,
2030 grün, dann von vorn).

**Schrift.** Barlow, die Schrift der Helper-Familie. Sie ist an Straßenschilder und Kennzeichen angelehnt und
passt hier noch besser als beim Rad. Fließtext in Barlow, Kennzeichen, Zahlen und Überschriften in Barlow
Semi Condensed. Alle Zahlen stehen in Tabellenziffern, damit Kilometerstände und Beträge untereinander passen.

**Form.** Wenig Karten. Listen sind Zeilen mit feinen Linien, Gruppen entstehen durch Abstand. Kästen gibt es
nur, wo etwas wirklich zusammengehört (rechte Cockpitspalte, Formulare). Das Kennzeichen hat die Form eines
echten Kennzeichens (schmaler blauer Euroband links), die Plakette ist rund mit Monatskranz.

**Bewegung.** Nur als Antwort: Das Erfassen-Blatt fährt hoch, ein abgehakter Punkt rutscht aus der Liste.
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

## 7. Bewusst nicht in Version 1

Gruppen, Einladungen, Mehrsprachigkeit, Fotos/Belege hochladen (stattdessen ein Feld für einen
Paperless-Link pro Eintrag), automatische Wiederholung von Kosten (Versicherung und Steuer laufen über die
Fristen).
