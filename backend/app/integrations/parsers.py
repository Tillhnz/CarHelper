"""Belege und Fahrzeugschein aus erkanntem Text (OCR) lesen.

Alles hier arbeitet nur auf Text, egal ob er aus Paperless-ngx oder aus Tesseract kommt. Ergebnis ist ein
Vorschlag: Art, vorausgefüllte Felder, Hinweise auf Lücken und ob er vollständig genug für eine automatische
Übernahme ist.
"""
from __future__ import annotations

import re
from datetime import date

# ---------- Zahlen und Daten ----------

_NUM = r"\d{1,3}(?:[.\s]\d{3})*(?:,\d{1,3})|\d+(?:[.,]\d{1,3})?"


def de_number(s: str) -> float | None:
    """„1.234,56“, „1234,56“, „48.12“ → float."""
    s = s.strip().replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


_DATE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b")


def find_dates(text: str) -> list[date]:
    out = []
    for d, m, y in _DATE.findall(text):
        year = int(y) + (2000 if len(y) == 2 else 0)
        try:
            out.append(date(year, int(m), int(d)))
        except ValueError:
            continue
    return out


def _first_date(text: str, near: list[str] | None = None, today: date | None = None) -> date | None:
    today = today or date.today()
    if near:
        for label in near:
            m = re.search(label + r"[^\n\d]{0,30}(\d{1,2}\.\d{1,2}\.(?:\d{4}|\d{2}))", text, re.I)
            if m:
                ds = find_dates(m.group(1))
                if ds and ds[0] <= today:
                    return ds[0]
    valid = [d for d in find_dates(text) if date(2000, 1, 1) <= d <= today]
    return valid[0] if valid else None


def _amount_after(text: str, labels: list[str]) -> float | None:
    """Betrag hinter einem der Stichworte, letzte Fundstelle gewinnt (Summen stehen unten)."""
    best = None
    for label in labels:
        for m in re.finditer(label + r"[^\n\d-]{0,40}?(-?\s?\d{1,3}(?:[.\s]\d{3})*,\d{2}|\d+\.\d{2})(?!\d)", text, re.I):
            val = de_number(m.group(1).replace("-", ""))
            if val is not None and 0 < val < 1_000_000:
                best = (m.start(), val) if best is None or m.start() > best[0] else best
    return best[1] if best else None


def _largest_amount(text: str) -> float | None:
    vals = [de_number(x) for x in re.findall(r"(?<![\d,.])(\d{1,3}(?:\.\d{3})*,\d{2})(?![\d,])", text)]
    vals = [v for v in vals if v and v < 1_000_000]
    return max(vals) if vals else None


# ---------- Art des Belegs ----------

FUEL_BRANDS = ["aral", "shell", "esso", "jet", "totalenergies", "total", "avia", "omv", "star", "hem", "bft", "agip",
               "eni", "westfalen", "raiffeisen", "orlen", "tamoil", "q1", "hoyer", "classic", "sprint", "score", "globus",
               "edeka", "real", "marktkauf", "oil!", "tankpool", "calpam", "freie tankstelle"]
_FUEL_WORDS = re.compile(r"\b(diesel|super\s?(e10|e5|plus|95|98)?|e10|benzin|ultimate|v-power|excellium|lpg|autogas|adblue)\b", re.I)
_LITERS = re.compile(r"(\d{1,3}[,.]\d{2,3})\s*(?:l|ltr|liter|litre)\b", re.I)
_PRICE_L = re.compile(r"(\d[,.]\d{2,3})\s*(?:eur|€)?\s*/\s*(?:l|ltr|liter)\b", re.I)

SERVICE_KEYS = {
    "oil": [r"motor[öo]l", r"[öo]lwechsel", r"[öo]lfilter", r"longlife"],
    "inspection": [r"inspektion", r"wartung nach herstellervorgabe", r"service\s?(?:paket|intervall)"],
    "brake_fluid": [r"bremsfl[üu]ssigkeit"],
    "brakes": [r"bremsbel[äa]g", r"bremsscheibe", r"bremsen pr[üu]fen"],
    "cabin_filter": [r"innenraumfilter", r"pollenfilter", r"staub-?\s?und\s?pollenfilter", r"aktivkohlefilter"],
    "air_filter": [r"luftfilter(?!.*innenraum)", r"luftfiltereinsatz"],
    "fuel_filter": [r"kraftstofffilter", r"dieselfilter"],
    "spark_plugs": [r"z[üu]ndkerze"],
    "timing_belt": [r"zahnriemen", r"wasserpumpe"],
    "gearbox_oil": [r"getriebe[öo]l", r"dsg-?\s?[öo]l", r"dsg-?\s?service"],
    "ac": [r"klima(?:service|anlage|wartung)", r"k[äa]ltemittel"],
    "coolant": [r"k[üu]hlmittel", r"frostschutz"],
    "battery": [r"starterbatterie", r"batterie(?:test|wechsel)?"],
    "wipers": [r"wischerbl[äa]tt"],
    "hu": [r"hauptuntersuchung", r"\b§\s?29\b", r"pr[üu]fbericht", r"\bhu\b", r"t[üu]v\b", r"dekra", r"\bgt[üu]\b", r"\bkü[sß]\b"],
    "gas": [r"gaspr[üu]fung", r"g\s?607", r"fl[üu]ssiggasanlage"],
    "seal": [r"dichtigkeitspr[üu]fung", r"feuchtigkeitsmessung"],
}

_WORKSHOP_WORDS = re.compile(r"\b(werkstatt|autohaus|kfz|reparatur|inspektion|arbeitswert|aw\b|lohn|ersatzteil|km-?stand|kilometerstand|laufleistung|prüfbericht|hauptuntersuchung)", re.I)
_INSURANCE = re.compile(r"(kfz-?versicherung|haftpflicht|vollkasko|teilkasko|versicherungsschein|beitragsrechnung|beitrag\b.*versicher)", re.I)
_TAX = re.compile(r"(kraftfahrzeugsteuer|kfz-?steuer|hauptzollamt)", re.I)
_REGISTRATION = re.compile(r"(zulassungsbescheinigung|fahrzeugschein|amtliches kennzeichen|fahrzeug-?identifizierungsnummer)", re.I)


def _odometer(text: str) -> int | None:
    m = re.search(r"(?:km-?stand|kilometerstand|laufleistung|tachostand|km\s?stand|kilometer)\s*[:.]?\s*(\d{1,3}(?:[.\s]\d{3})+|\d{3,7})", text, re.I)
    if not m:
        return None
    val = int(re.sub(r"\D", "", m.group(1)))
    return val if 0 < val < 3_000_000 else None


def _station(text: str) -> str | None:
    head = text[:400].lower()
    for b in FUEL_BRANDS:
        if re.search(r"\b" + re.escape(b) + r"\b", head):
            return b.upper() if len(b) <= 4 else b.capitalize()
    return None


def classify(text: str) -> str:
    if _REGISTRATION.search(text) and re.search(r"[A-HJ-NPR-Z0-9]{17}", text.replace(" ", "")):
        return "vehicle"
    fuel_hits = bool(_FUEL_WORDS.search(text)) + bool(_LITERS.search(text)) + bool(_PRICE_L.search(text))
    if fuel_hits >= 2 and not _WORKSHOP_WORDS.search(text):
        return "fuel"
    if _TAX.search(text):
        return "tax"
    if _INSURANCE.search(text):
        return "insurance"
    if _WORKSHOP_WORDS.search(text) or any(re.search(p, text, re.I) for ps in SERVICE_KEYS.values() for p in ps):
        return "service"
    return "other"


# ---------- Einzelne Belegarten ----------

def parse_fuel(text: str, today: date | None = None) -> dict:
    liters = None
    m = _LITERS.search(text)
    if m:
        liters = de_number(m.group(1))
    price_l = None
    m = _PRICE_L.search(text)
    if m:
        price_l = de_number(m.group(1))
    total = _amount_after(text, [r"summe", r"gesamt", r"total", r"zu zahlen", r"betrag", r"bezahlt", r"karte", r"ec-?cash", r"girocard"])
    if total is None and liters and price_l:
        total = round(liters * price_l, 2)
    if liters is None and total and price_l:
        liters = round(total / price_l, 2)
    when = _first_date(text, today=today)
    tm = re.search(r"\b\d{1,2}\.\d{1,2}\.(?:\d{4}|\d{2})\s+(\d{1,2}):(\d{2})\b", text)
    data = {"date": when.isoformat() if when else None, "liters": liters, "total_cost": total,
            "station": _station(text), "full": True, "odometer": _odometer(text),
            "time": f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else None}
    notes = []
    if liters is None:
        notes.append("Literzahl nicht erkannt")
    if total is None:
        notes.append("Betrag nicht erkannt")
    if when is None:
        notes.append("Datum nicht erkannt")
    m = _FUEL_WORDS.search(text)
    return {"kind": "fuel", "data": data, "notes": notes, "fuel_word": m.group(1).lower() if m else None}


def match_items(text: str) -> list[str]:
    keys = []
    for key, pats in SERVICE_KEYS.items():
        if any(re.search(p, text, re.I) for p in pats):
            keys.append(key)
    return keys


def parse_service(text: str, today: date | None = None) -> dict:
    total = _amount_after(text, [r"gesamtbetrag", r"rechnungsbetrag", r"endbetrag", r"zu zahlen", r"brutto", r"gesamt", r"summe"])
    if total is None:
        total = _largest_amount(text)
    when = _first_date(text, near=[r"rechnungsdatum", r"datum", r"pr[üu]fdatum", r"leistungsdatum"], today=today)
    keys = match_items(text)
    workshop = None
    for line in text.splitlines()[:6]:
        line = line.strip()
        if 3 <= len(line) <= 60 and re.search(r"(autohaus|werkstatt|kfz|gmbh|t[üu]v|dekra|gt[üu]|service)", line, re.I):
            workshop = line
            break
    titles = {"hu": "Hauptuntersuchung", "inspection": "Inspektion", "oil": "Ölwechsel", "brake_fluid": "Bremsflüssigkeit",
              "timing_belt": "Zahnriemenwechsel", "gas": "Gasprüfung", "seal": "Dichtigkeitsprüfung", "ac": "Klimaservice"}
    title = next((titles[k] for k in ("hu", "inspection", "timing_belt", "oil", "gas", "seal", "brake_fluid", "ac") if k in keys), "Werkstatt")
    next_hu = None
    m = re.search(r"n[äa]chste\s+(?:hu|hauptuntersuchung)[^\d]{0,20}(\d{1,2})\s*[/.]\s*(\d{4}|\d{2})", text, re.I)
    if m:
        mon, yr = int(m.group(1)), int(m.group(2))
        yr += 2000 if yr < 100 else 0
        if 1 <= mon <= 12:
            next_hu = f"{yr:04d}-{mon:02d}"
    data = {"date": when.isoformat() if when else None, "odometer": _odometer(text), "title": title, "workshop": workshop,
            "cost": total, "item_keys": keys, "next_hu": next_hu}
    notes = []
    if not keys:
        notes.append("Keine Planpunkte erkannt")
    if data["odometer"] is None:
        notes.append("Kilometerstand nicht erkannt")
    if when is None:
        notes.append("Datum nicht erkannt")
    return {"kind": "service", "data": data, "notes": notes}


def parse_expense(text: str, category: str, today: date | None = None) -> dict:
    labels = [r"jahresbeitrag", r"beitrag", r"zu zahlen", r"betrag", r"gesamt", r"summe", r"steuer"]
    total = _amount_after(text, labels) or _largest_amount(text)
    when = _first_date(text, near=[r"datum", r"f[äa]llig", r"bescheid vom"], today=today)
    notes = [] if total else ["Betrag nicht erkannt"]
    recurring = 12 if category in ("versicherung", "steuer") else None
    return {"kind": "expense", "data": {"date": when.isoformat() if when else None, "category": category, "amount": total,
                                        "recurring_months": recurring}, "notes": notes}


# ---------- Fahrzeugschein (Zulassungsbescheinigung Teil I) ----------

MAKES = {
    "VOLKSWAGEN": "VW", "VW": "VW", "FORD": "Ford", "AUDI": "Audi", "BMW": "BMW", "MERCEDES": "Mercedes-Benz", "OPEL": "Opel",
    "SKODA": "Škoda", "SEAT": "Seat", "CUPRA": "Cupra", "RENAULT": "Renault", "PEUGEOT": "Peugeot", "CITROEN": "Citroën",
    "FIAT": "Fiat", "TOYOTA": "Toyota", "HYUNDAI": "Hyundai", "KIA": "Kia", "MAZDA": "Mazda", "NISSAN": "Nissan", "VOLVO": "Volvo",
    "DACIA": "Dacia", "TESLA": "Tesla", "MINI": "Mini", "PORSCHE": "Porsche", "SUZUKI": "Suzuki", "HONDA": "Honda",
    "MITSUBISHI": "Mitsubishi", "SMART": "smart",
}
_VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")
_VIN_FIX = str.maketrans({"O": "0", "I": "1", "Q": "0"})
_PLATE = re.compile(r"\b([A-ZÄÖÜ]{1,3})[-\s]([A-Z]{1,2})\s?(\d{1,4}[EH]?)\b")


def parse_registration(text: str, today: date | None = None) -> dict:
    up = text.upper()
    vin = None
    for line in up.splitlines():
        tokens = [t for t in re.split(r"\s+", line) if t]
        runs = [t for t in tokens if len(t) == 17] + ["".join(tokens)]
        for run in runs:
            for m in re.finditer(r"(?<![A-Z0-9])[A-Z0-9]{17,18}(?![A-Z0-9])", run):
                cand = m.group(0)
                if len(cand) == 18:  # Feldbuchstabe „E“ vor der FIN mitgelesen
                    cand = cand[1:]
                cand = cand.translate(_VIN_FIX)  # I, O, Q kommen in einer FIN nicht vor: typische Lesefehler
                if _VIN.fullmatch(cand) and len(re.findall(r"\d", cand)) >= 3 and re.search(r"[A-Z]", cand):
                    vin = cand
                    break
            if vin:
                break
        if vin:
            break
    plate = None
    for m in _PLATE.finditer(up):
        if m.group(1) not in ("DE", "EG", "KW", "PS", "CM"):
            plate = f"{m.group(1)}-{m.group(2)} {m.group(3)}"
            break
    first_reg = _first_date(up, near=[r"ERSTZULASSUNG", r"\(B\)", r"\bB\b"], today=today)
    make = next((MAKES[k] for k in MAKES if re.search(r"\b" + k + r"\b", up)), None)
    fuel = None
    for word, val in (("ELEKTR", "elektro"), ("HYBR", "hybrid"), ("DIESEL", "diesel"), ("FLÜSSIGGAS", "lpg"), ("LPG", "lpg"),
                      ("ERDGAS", "cng"), ("BENZIN", "benzin"), ("SUPER", "benzin")):
        if word in up:
            fuel = val
            break
    power = None
    m = re.search(r"\b(\d{2,3})\s*/\s*(\d{4})\b", up)  # P.2/P.4: „103 / 4200“
    if m and 20 <= int(m.group(1)) <= 600:
        power = int(m.group(1))
    body = None
    for word, val in (("WOHNMOBIL", "camper"), ("KOMBILIMOUSINE", "kombi"), ("MEHRZWECK", "van"), ("KASTENWAGEN", "transporter"),
                      ("GELÄNDE", "suv"), ("SCHRÄGHECK", "kleinwagen"), ("LIMOUSINE", "limousine")):
        if word in up:
            body = val
            break
    data = {k: v for k, v in {
        "plate": plate, "vin": vin, "first_registration": first_reg.isoformat() if first_reg else None,
        "year": first_reg.year if first_reg else None, "make": make, "fuel": fuel, "power_kw": power, "body": body,
    }.items() if v is not None}
    notes = [] if vin else ["FIN nicht erkannt"]
    return {"kind": "vehicle", "data": data, "notes": notes}


def parse_diagnosis(text: str, today: date | None = None) -> dict:
    from . import carly  # carly nutzt Hilfen aus diesem Modul
    res = carly.parse_report(text, today)
    notes = []
    if res["odometer"] is None:
        notes.append("Kilometerstand fehlt")
    data = {"date": res["date"], "odometer": res["odometer"], "codes": res["codes"], "vin": res["vin"]}
    return {"kind": "diagnosis", "data": data, "notes": notes}


def parse_document(text: str, today: date | None = None) -> dict:
    from . import carly
    if carly.looks_like_report(text):
        return parse_diagnosis(text, today)
    kind = classify(text)
    if kind == "fuel":
        return parse_fuel(text, today)
    if kind == "service":
        return parse_service(text, today)
    if kind == "insurance":
        return parse_expense(text, "versicherung", today)
    if kind == "tax":
        return parse_expense(text, "steuer", today)
    if kind == "vehicle":
        return parse_registration(text, today)
    res = parse_expense(text, "sonstiges", today)
    res["notes"].append("Art des Belegs nicht sicher erkannt")
    return res
