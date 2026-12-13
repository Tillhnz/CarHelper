"""Feste Kataloge: Standard-Wartungsplan, Kostenarten, Fehlercode-Deutung.

Die Intervalle sind Richtwerte für ältere und mittelalte Pkw. Maßgeblich ist immer der Serviceplan des
Herstellers; jeder Wert lässt sich am Fahrzeug ändern.
"""
import re

BODIES = {
    "kleinwagen": "Kleinwagen", "limousine": "Limousine", "kombi": "Kombi", "suv": "SUV",
    "van": "Van", "transporter": "Transporter", "camper": "Camper", "sonstiges": "Sonstiges",
}
FUELS = {"benzin": "Benzin", "diesel": "Diesel", "hybrid": "Hybrid", "elektro": "Elektro", "lpg": "Autogas", "cng": "Erdgas"}
TRANSMISSIONS = {"manuell": "Schaltgetriebe", "automatik": "Automatik"}

EXPENSE_CATEGORIES = {
    "versicherung": "Versicherung",
    "steuer": "Kfz-Steuer",
    "reparatur": "Reparatur",
    "teile": "Teile und Zubehör",
    "reifen": "Reifen",
    "pflege": "Pflege und Wäsche",
    "parken": "Parken",
    "maut": "Maut und Vignette",
    "pruefung": "Prüfungen (HU, Gas …)",
    "camping": "Camping und Stellplatz",
    "sonstiges": "Sonstiges",
}

# key, Titel, Art, km, Monate, Hinweis, Bedingung
_PLAN = [
    ("hu", "Hauptuntersuchung (HU/AU)", "deadline", None, 24,
     "Der Termin steht auf der Plakette am hinteren Kennzeichen und im Fahrzeugschein. Trag ihn als feste "
     "Fälligkeit ein. Bei Neuwagen ist die erste HU nach 36 Monaten fällig.", None),
    ("insurance", "Versicherung prüfen", "deadline", None, 12,
     "Viele Verträge laufen bis zum 31.12. und sind bis zum 30.11. kündbar. Trag den Stichtag deines Vertrags ein.", None),
    ("oil", "Ölwechsel mit Ölfilter", "service", 15000, 12,
     "Mit LongLife-Service oft bis 30.000 km oder 24 Monate. Das Serviceheft entscheidet.", "combustion"),
    ("inspection", "Inspektion", "service", 30000, 24, "Umfang laut Serviceplan.", None),
    ("brake_fluid", "Bremsflüssigkeit wechseln", "service", None, 24,
     "Bremsflüssigkeit zieht Wasser. Viele Hersteller verlangen den ersten Wechsel nach 3 Jahren, dann alle 2.", None),
    ("brakes", "Bremsen prüfen (Beläge, Scheiben)", "service", 20000, 12, None, None),
    ("cabin_filter", "Innenraumfilter (Pollenfilter)", "service", 15000, 12, None, None),
    ("air_filter", "Luftfilter", "service", 60000, 48, None, "combustion"),
    ("fuel_filter", "Kraftstofffilter", "service", 60000, 48, "Bei Diesel wichtig, Wasser im Filter schadet der Einspritzung.", "diesel"),
    ("spark_plugs", "Zündkerzen", "service", 60000, 48, None, "petrol"),
    ("timing_belt", "Zahnriemen mit Wasserpumpe", "service", None, None,
     "Das Intervall hängt vom Motor ab (Motorkennbuchstabe) und steht im Serviceplan. Trag es unbedingt ein: Ein "
     "gerissener Zahnriemen kostet meist den Motor. Hat dein Motor eine Steuerkette, lösche diesen Punkt.", "combustion"),
    ("gearbox_oil", "Getriebeöl Automatik", "service", 60000, None,
     "Nasse Doppelkupplungsgetriebe (z. B. DSG DQ250) bekommen alle 60.000 km neues Öl, trockene meist keinen festen "
     "Wechsel. Wandlerautomaten je nach Hersteller.", "automatic"),
    ("coolant", "Kühlmittel und Frostschutz prüfen", "service", None, 12, "Am besten im Herbst.", None),
    ("ac", "Klimaservice", "service", None, 24, "Kältemittel und Trockner; Desinfektion bei muffigem Geruch.", None),
    ("battery", "Starterbatterie prüfen", "service", None, 12, "Vor dem Winter. Ruhespannung unter 12,4 V heißt: laden oder testen lassen.", None),
    ("wipers", "Wischerblätter", "service", None, 12, None, None),
    # Wohnaufbau
    ("gas", "Gasprüfung (G 607)", "deadline", None, 24,
     "Seit 2020 kein Teil der HU mehr, aber empfohlen. Viele Campingplätze, Fähren und Versicherungen fragen danach.", "camper"),
    ("seal", "Dichtigkeitsprüfung Wohnaufbau", "deadline", None, 12,
     "Hersteller verlangen sie oft jährlich, damit die Dichtigkeitsgarantie gilt. Bei Aufstelldächern Balg und Dichtungen mitprüfen lassen.", "camper"),
    ("water", "Frischwasser reinigen und desinfizieren", "service", None, 12, "Vor der ersten Tour der Saison.", "camper"),
    ("aux_battery", "Aufbaubatterie prüfen", "service", None, 12, "Im Winterlager regelmäßig laden.", "camper"),
]


def _applies(cond: str | None, fuel: str, transmission: str, body: str) -> bool:
    if cond is None:
        return True
    combustion = fuel != "elektro"
    return {
        "combustion": combustion,
        "diesel": fuel == "diesel",
        "petrol": fuel in ("benzin", "hybrid", "lpg", "cng"),
        "automatic": transmission == "automatik" and combustion,
        "camper": body == "camper",
    }.get(cond, True)


def default_plan(fuel: str, transmission: str, body: str) -> list[dict]:
    return [
        {"key": k, "title": t, "kind": kind, "interval_km": km, "interval_months": mo, "hint": hint, "position": i}
        for i, (k, t, kind, km, mo, hint, cond) in enumerate(_PLAN)
        if _applies(cond, fuel, transmission, body)
    ]


# ---------- Fehlercodes ----------

_AREA = {"P": "Antrieb (Motor, Getriebe)", "C": "Fahrwerk", "B": "Karosserie", "U": "Vernetzung (Steuergeräte, CAN)"}
_P_SUB = {
    "0": "Kraftstoff-, Luftmessung und Abgas-Zusatzsysteme", "1": "Kraftstoff- und Luftmessung",
    "2": "Kraftstoff- und Luftmessung (Einspritzung)", "3": "Zündung und Zündaussetzer",
    "4": "Abgasnachbehandlung", "5": "Geschwindigkeit, Leerlauf, Hilfseingänge",
    "6": "Steuergerät und Ausgänge", "7": "Getriebe", "8": "Getriebe", "9": "Getriebe", "A": "Hybridantrieb",
}

# Häufige allgemeine Codes, eigene Kurzbeschreibungen
COMMON = {
    "P0087": "Kraftstoffdruck im Rail zu niedrig",
    "P0088": "Kraftstoffdruck im Rail zu hoch",
    "P0100": "Luftmassenmesser: Stromkreis gestört",
    "P0101": "Luftmassenmesser: Messwert unplausibel",
    "P0102": "Luftmassenmesser: Signal zu niedrig",
    "P0115": "Kühlmitteltemperaturgeber: Stromkreis gestört",
    "P0128": "Kühlmitteltemperatur bleibt zu niedrig (Thermostat?)",
    "P0171": "Gemisch zu mager (Bank 1)",
    "P0172": "Gemisch zu fett (Bank 1)",
    "P0234": "Ladedruck zu hoch",
    "P0299": "Ladedruck zu niedrig",
    "P0300": "Zündaussetzer, mehrere Zylinder",
    "P0301": "Zündaussetzer Zylinder 1",
    "P0302": "Zündaussetzer Zylinder 2",
    "P0303": "Zündaussetzer Zylinder 3",
    "P0304": "Zündaussetzer Zylinder 4",
    "P0335": "Kurbelwellensensor: Stromkreis gestört",
    "P0340": "Nockenwellensensor: Stromkreis gestört",
    "P0380": "Glühkerzen: Stromkreis gestört",
    "P0401": "Abgasrückführung: Durchfluss zu gering",
    "P0402": "Abgasrückführung: Durchfluss zu hoch",
    "P0403": "Abgasrückführung: Ansteuerung gestört",
    "P0420": "Katalysator: Wirkungsgrad zu gering (Bank 1)",
    "P0442": "Tankentlüftung: kleines Leck",
    "P0455": "Tankentlüftung: großes Leck",
    "P0480": "Kühlerlüfter: Ansteuerung gestört",
    "P0500": "Geschwindigkeitssignal fehlt",
    "P0562": "Bordspannung zu niedrig",
    "P0563": "Bordspannung zu hoch",
    "P0600": "Kommunikation im Steuergerät gestört",
    "P0700": "Getriebesteuerung meldet einen Fehler",
    "P2002": "Partikelfilter: Wirkungsgrad zu gering",
    "P2015": "Saugrohrklappe: Stellung unplausibel",
    "P2263": "Ladedrucksystem: Leistung unzureichend",
    "P2452": "Differenzdrucksensor Partikelfilter: Stromkreis gestört",
    "P2453": "Differenzdrucksensor Partikelfilter: Messwert unplausibel",
    "P242F": "Partikelfilter: Ascheanteil zu hoch",
    "U0100": "Keine Verbindung zum Motorsteuergerät",
    "U0101": "Keine Verbindung zum Getriebesteuergerät",
    "U0121": "Keine Verbindung zum ABS-Steuergerät",
    "U0155": "Keine Verbindung zum Kombiinstrument",
}

_OBD = re.compile(r"^([PCBU])([0-3])([0-9A-F])([0-9A-F]{2})([0-9A-F]{2})?$")  # optional Fehlerart (P018100)


def describe_dtc(code: str) -> dict:
    """Deutet einen OBD-Fehlercode (z. B. P0401). Herstellercodes (z. B. VAG 01314) bleiben ohne Deutung."""
    c = (code or "").strip().upper().replace(" ", "")
    m = _OBD.match(c)
    if not m:
        return {"code": c, "standard": False, "area": None, "generic": None, "subsystem": None, "description": None}
    letter, kind, sub = m.group(1), m.group(2), m.group(3)
    generic = kind in ("0", "2") or (letter == "P" and kind == "3" and sub >= "4")
    return {
        "code": c,
        "standard": True,
        "area": _AREA[letter],
        "generic": generic,
        "subsystem": _P_SUB.get(sub) if letter == "P" and kind in ("0", "1", "2") else None,
        "description": COMMON.get(c[:5]),
    }
