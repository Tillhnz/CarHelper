"""Carly-Berichte (und ähnliche Diagnose-Berichte) lesen.

Carly exportiert Diagnose als PDF oder man macht Bildschirmfotos. Das Layout ändert sich mit jeder App-Version,
deshalb liest der Parser keine feste Struktur, sondern sucht im Text:
- Fehlercodes: OBD-Codes (P0401), VAG-Codes (18010 …), Hex-Codes (0x4F81, BMW/Mercedes)
- das Steuergerät, unter dessen Überschrift ein Code steht
- Kilometerstand, Datum und FIN
Ergebnis ist eine Vorschau; was übernommen wird, entscheidet der Nutzer.
"""
from __future__ import annotations

import io
import re
from datetime import date

from . import ocr
from .parsers import de_number, find_dates

MAX_PAGES_OCR = 6

_OBD = re.compile(r"(?<![A-Za-z0-9])([PCBU][0-3][0-9A-F]{3})(?![0-9A-Za-z])")
_VAG = re.compile(r"^\s*(?:(?:fehler(?:code)?|code|dtc)\s*[:#]?\s*)?(\d{5})(?:\s*\(\$?[0-9A-F]{4}\))?\s*[-–:|]?\s*(\D.{3,})$", re.I)
_HEX = re.compile(r"^\s*(?:(?:fehler(?:code)?|code|dtc)\s*[:#]?\s*)?"
                  r"(0x[0-9A-F]{4,6}|(?=[0-9A-F]{4,6}\b)(?=[0-9A-F]*[A-F])(?=[0-9A-F]*\d)[0-9A-F]{4,6})"
                  r"\s*[-–:|]\s*(.{4,})$")
_VIN = re.compile(r"\b([A-HJ-NPR-Z0-9]{17})\b")
_ODO = re.compile(r"(?:kilometerstand|km[- ]?stand|laufleistung|tachostand|gesamtkilometer|mileage|odometer)"
                  r"[^\d\n]{0,25}(\d{1,3}(?:[.,\s']\d{3})+|\d{3,7})\s*(km|mi|miles|meilen)?", re.I)
_DATE_LABEL = re.compile(r"(?:datum|date|erstellt|scan|bericht vom|report)[^\n\d]{0,20}(\d{1,2}\.\d{1,2}\.\d{2,4}|\d{4}-\d{2}-\d{2})", re.I)
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")

_MODULE_WORDS = re.compile(
    r"(motor|engine|getriebe|transmission|gearbox|abs|esp|bremse|brake|airbag|srs|klima|climat|hvac|komfort|comfort|"
    r"gateway|kombi|instrument|cluster|bordnetz|zentralelektrik|central electric|body control|lenk|steering|"
    r"park|einpark|radio|navi|infotain|multimedia|tür|door|sitz|seat|licht|light|reifen|tyre|tire|allrad|haldex|"
    r"awd|4motion|standheizung|heater|anhänger|trailer|zugang|access|wegfahr|immobili|kamera|camera|adblue|scr|"
    r"abgas|exhaust|partikel|dpf|steuergerät|control unit|\bdme\b|\bdde\b|\begs\b|\becu\b|\btcu\b|\btcm\b|\bbcm\b|"
    r"\bfem\b|\bbdc\b|\bsam\b)", re.I)
_STATUS = [
    (re.compile(r"sporadisch|intermittent|nicht aktiv|inaktiv|passiv|passive|stored|gespeichert|historisch", re.I), "sporadisch"),
    (re.compile(r"statisch|aktiv|active|permanent|current|aktuell", re.I), "aktiv"),
]
_NOISE = re.compile(r"^(seite|page)\s*\d+|carly|www\.|https?://|©", re.I)


def extract_text(data: bytes, content_type: str, filename: str = "") -> tuple[str, str]:
    """Text aus PDF, Bild oder Textdatei. Zweiter Wert: Herkunft (pdf, ocr, text)."""
    name = (filename or "").lower()
    ct = (content_type or "").lower()
    if ct == "application/pdf" or name.endswith(".pdf") or data[:5] == b"%PDF-":
        text = _pdf_text(data)
        if len(re.sub(r"\s", "", text)) >= 40:
            return text, "pdf"
        if not ocr.available():
            raise RuntimeError("Das PDF enthält keinen Text, und die Texterkennung ist auf diesem Server nicht installiert")
        return _pdf_ocr(data), "ocr"
    if ct.startswith("image/") or name.endswith((".png", ".jpg", ".jpeg", ".webp", ".heic")):
        if not ocr.available():
            raise RuntimeError("Die Texterkennung ist auf diesem Server nicht installiert")
        suffix = ".png" if ("png" in ct or name.endswith(".png")) else ".jpg"
        return ocr.image_to_text(data, suffix), "ocr"
    try:
        return data.decode("utf-8"), "text"
    except UnicodeDecodeError:
        return data.decode("latin-1", "replace"), "text"


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:40])
    except Exception as e:  # beschädigte oder verschlüsselte PDFs
        raise RuntimeError("Das PDF lässt sich nicht lesen") from e


def _pdf_ocr(data: bytes) -> str:
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(data)
    out = []
    for i in range(min(len(pdf), MAX_PAGES_OCR)):
        img = pdf[i].render(scale=2.5).to_pil()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        out.append(ocr.image_to_text(buf.getvalue(), ".png"))
    return "\n".join(out)


# ---------- Text deuten ----------

def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" -–:|•·*\t")
    return s[:300]


def _status(chunk: str) -> str | None:
    for rx, label in _STATUS:
        if rx.search(chunk):
            return label
    return None


def _is_module(line: str) -> str | None:
    s = _clean(line)
    if not s or len(s) > 70 or _OBD.search(s) or re.search(r"\d{5}", s):
        return None
    m = re.match(r"^(.*?)\s*[\(\[]\s*(?:adresse\s*)?([0-9A-F]{2}|0x[0-9A-F]+)\s*[\)\]]\s*:?$", s, re.I)
    if m and m.group(1):
        return _clean(m.group(1))
    if s.endswith(":") and _MODULE_WORDS.search(s):
        return s.rstrip(":").strip()
    if _MODULE_WORDS.search(s) and len(s.split()) <= 5 and not re.search(r"[.!?]$", s) and not _status(s):
        return s
    return None


def _find_codes(lines: list[str]) -> list[dict]:
    out, seen = [], set()
    module = None
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line or _NOISE.search(line):
            continue
        hits: list[tuple[str, str]] = []
        for m in _OBD.finditer(line):
            rest = line[m.end():]
            rest = re.sub(r"^\s*[0-9A-F]{2}(?=\s)", "", rest)  # Fehlerart-Byte wie „P0401 00“
            hits.append((m.group(1), rest))
        if not hits:
            m = _VAG.match(line)
            if m and not re.match(r"\s*(km|mi|meilen|miles)\b", m.group(2), re.I) and len(m.group(2).split()) >= 2:
                hits.append((m.group(1), m.group(2)))
        if not hits:
            m = _HEX.match(line)
            if m and not re.fullmatch(r"\d+", m.group(1)):
                code = m.group(1).upper().replace("0X", "0x")
                hits.append((code, m.group(2)))
        if not hits:
            mod = _is_module(line)
            if mod:
                module = mod
            continue
        nxt_lines = []
        for ln in lines[i + 1:i + 3]:
            if _OBD.search(ln) or _VAG.match(ln) or _HEX.match(ln) or _is_module(ln):
                break
            nxt_lines.append(ln)
        follow = " ".join(nxt_lines)
        for code, rest in hits:
            desc = _clean(rest)
            if len(desc) < 4:
                nxt = next((ln for ln in lines[i + 1:i + 3] if ln.strip() and not _OBD.search(ln.upper())
                            and not _is_module(ln)), "")
                desc = _clean(nxt)
            desc = re.sub(r"\b(status|zustand)\s*:?\s*\S+$", "", desc, flags=re.I).strip()
            desc = re.sub(r"\s+(aktiv|active|sporadisch|intermittent|statisch|passiv|passive|gespeichert|stored)$", "",
                          desc, flags=re.I).strip()
            key = (code, module)
            if key in seen:
                continue
            seen.add(key)
            out.append({"code": code, "description": desc or None, "module": module,
                        "status": _status(line + " " + follow)})
    return out


def _date(text: str, today: date) -> date | None:
    m = _DATE_LABEL.search(text)
    cand = []
    if m:
        s = m.group(1)
        iso = _ISO.match(s)
        cand = [date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))] if iso else find_dates(s)
    if not cand:
        cand = find_dates(text) + [date(int(y), int(mo), int(d)) for y, mo, d in _ISO.findall(text)
                                   if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31]
    cand = [d for d in cand if date(2000, 1, 1) <= d <= today]
    return cand[0] if cand else None


def _odometer(text: str) -> int | None:
    best = None
    for m in _ODO.finditer(text):
        raw = m.group(1)
        n = float(re.sub(r"[.,\s']", "", raw)) if re.search(r"[.,\s']\d{3}$", raw) else de_number(raw)
        if n is None:
            continue
        if m.group(2) and m.group(2).lower() in ("mi", "miles", "meilen"):
            n *= 1.609344
        n = int(round(n))
        if 0 < n < 3_000_000:
            best = n if best is None else best  # erste Nennung gewinnt (meist der Tachostand oben)
    return best


def parse_report(text: str, today: date | None = None) -> dict:
    today = today or date.today()
    lines = [ln for ln in text.splitlines()]
    flat = text.replace(" ", "")
    vin = next((v for v in _VIN.findall(flat.upper()) if re.search(r"\d", v) and re.search(r"[A-Z]", v)), None)
    codes = _find_codes(lines)
    d = _date(text, today)
    return {
        "codes": codes,
        "date": d.isoformat() if d else None,
        "odometer": _odometer(text),
        "vin": vin,
        "carly": "carly" in text.lower(),
    }


def looks_like_report(text: str) -> bool:
    """Für Paperless: Diagnose-Bericht statt Rechnung?"""
    low = text.lower()
    if not ("carly" in low or "diagnose" in low or "fehlerspeicher" in low or "fehlercode" in low or "diagnostic" in low):
        return False
    return bool(_find_codes(text.splitlines()))
