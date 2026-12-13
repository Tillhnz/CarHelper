"""Carly-Berichte (und ähnliche Diagnose-Berichte) lesen.

Carly teilt den Diagnosebericht als Link auf eine Webseite (reports-html.mycarly.io). Die lässt sich im Browser
als .mht speichern, als PDF drucken oder abfotografieren. Für die Webseite gibt es einen eigenen Leser, der ihre
Struktur kennt (Steuergerät, Code, Beschreibung, Bewertung, letztes Vorkommen in km). Für alles andere sucht der
Parser ohne feste Struktur im Text:
- Fehlercodes: OBD-Codes (P0401), VAG-Codes (18010 …), Hex-Codes (0x4F81, BMW/Mercedes)
- das Steuergerät, unter dessen Überschrift ein Code steht
- Kilometerstand, Datum und FIN
Ergebnis ist eine Vorschau; was übernommen wird, entscheidet der Nutzer.
"""
from __future__ import annotations

import email
import io
import re
from datetime import date
from html.parser import HTMLParser

from . import ocr
from .parsers import de_number, find_dates

MAX_PAGES_OCR = 6

# OBD-Code, bei Carly oft mit Fehlerart-Byte (P018100); VAG-Codes als DTC_01444
_OBD = re.compile(r"(?<![A-Za-z0-9_])([PCBU][0-3][0-9A-F]{3}(?:[0-9A-F]{2})?|DTC_\d{5})(?![0-9A-Za-z])")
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
    r"(motor|engine|getriebe|transmission|gearbox|\babs\b|\besp\b|bremse|brake|airbag|srs|klima|climat|hvac|komfort|comfort|"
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


SEVERITY = {"critical": "kritisch", "severe": "schlecht", "moderate": "akzeptabel"}


def html_from_mht(data: bytes) -> str | None:
    """Gespeicherte Webseite (.mht/.mhtml, Chrome „Seite speichern“) → HTML-Teil."""
    head = data[:2000].decode("latin-1", "replace").lower()
    if "multipart/related" not in head and "mime-version" not in head:
        return None
    msg = email.message_from_bytes(data)
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            raw = part.get_payload(decode=True) or b""
            return raw.decode(part.get_content_charset() or "utf-8", "replace")
    return None


class _CarlyHtml(HTMLParser):
    """Liest die Struktur der Carly-Berichtsseite."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, str]] = []
        self.make = None
        self.date = None
        self.codes: list[dict] = []
        self.module = None
        self.cur: dict | None = None
        self.field = None
        self.buf = ""
        self.in_issues = False
        self.passed: list[str] = []
        self.in_passed = False

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        self.stack.append((tag, cls))
        if tag == "section" and "fault-report-issues" in cls:
            self.in_issues = True
        if tag == "section" and "fault-report-passed" in cls:
            self.in_passed, self.in_issues = True, False
        if tag in ("h2", "h3", "h4", "p", "dd", "time", "li") or (tag == "span" and cls.startswith("issue-")):
            self.field, self.buf = (tag, cls), ""
        if self.in_issues and tag == "section" and any(t == "article" for t, _ in self.stack[:-1]):
            self.cur = {"code": None, "description": None, "module": self.module, "severity": None, "km": None}

    def handle_endtag(self, tag):
        text = re.sub(r"\s+", " ", self.buf).strip()
        ftag, fcls = self.field or (None, "")
        if ftag == tag:
            parents = [t for t, _ in self.stack]
            if tag == "h2" and "header" in parents and not self.make:
                self.make = text or None
            elif tag == "time" and not self.date:
                self.date = text
            elif tag == "h3" and self.in_issues and "article" not in parents:
                self.module = text or None
            elif self.cur is not None and tag == "h4":
                self.cur["code"] = text
            elif self.cur is not None and tag == "p":
                self.cur["description"] = text or None
            elif self.cur is not None and tag == "span":
                self.cur["severity"] = SEVERITY.get(fcls.replace("issue-", ""), text.lower() or None)
            elif self.cur is not None and tag == "dd":
                m = re.search(r"(\d[\d.\s]*)\s*(km|mi)?", text)
                if m:
                    n = int(re.sub(r"\D", "", m.group(1)))
                    self.cur["km"] = round(n * 1.609344) if (m.group(2) or "").lower() == "mi" else n
            elif tag == "li" and self.in_passed and text:
                self.passed.append(text)
            self.field = None
        if tag == "section" and self.cur is not None and self.stack and self.stack[-1][0] == "section" \
                and any(t == "article" for t, _ in self.stack[:-1]):
            if self.cur.get("code"):
                self.codes.append(self.cur)
            self.cur = None
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_data(self, data):
        if self.field:
            self.buf += data


def parse_carly_html(html: str, today: date | None = None) -> dict | None:
    """Carly-Berichtsseite → Ergebnis wie parse_report, oder None, wenn es keine Carly-Seite ist."""
    if "fault-report" not in html:
        return None
    p = _CarlyHtml()
    p.feed(html)
    today = today or date.today()
    d = None
    if p.date:
        found = find_dates(p.date)
        d = found[0] if found and found[0] <= today else None
    codes = []
    for c in p.codes:
        status = {"kritisch": "aktiv"}.get(c["severity"] or "")
        codes.append({"code": c["code"].upper().replace(" ", ""), "description": c["description"], "module": c["module"],
                      "status": status, "severity": c["severity"], "km": c["km"]})
    kms = [c["km"] for c in codes if c["km"]]
    return {"codes": codes, "date": d.isoformat() if d else None, "odometer": None, "min_odometer": max(kms) if kms else None,
            "vin": None, "carly": True, "make": p.make, "passed": p.passed}


def html_to_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|h\d|section|article|dd|dt|td)>", "\n", html)
    text = re.sub(r"<[^>]+>", " ", html)
    import html as _h
    return "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in _h.unescape(text).splitlines())


def read_report(data: bytes, content_type: str, filename: str = "", today: date | None = None) -> tuple[dict, str]:
    """Datei → (Ergebnis, Herkunft). Herkunft: carly-web, html, pdf, ocr, text."""
    name = (filename or "").lower()
    html = html_from_mht(data)
    if html is None and (name.endswith((".html", ".htm")) or "html" in (content_type or "").lower()
                         or data[:200].lstrip().lower().startswith((b"<!doctype html", b"<html"))):
        html = data.decode("utf-8", "replace")
    if html is not None:
        res = parse_carly_html(html, today)
        if res is not None:
            return res, "carly-web"
        return parse_report(html_to_text(html), today), "html"
    text, how = extract_text(data, content_type, filename)
    return parse_report(text, today), how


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


def _line_codes(line: str) -> bool:
    return bool(_OBD.search(line) or _VAG.match(line) or _HEX.match(line))


def _find_codes(lines: list[str]) -> list[dict]:
    out, seen = [], set()
    module = None
    lines = [ln.strip() for ln in lines if ln.strip() and not _NOISE.search(ln)]
    used_as_desc: set[int] = set()
    for i, line in enumerate(lines):
        hits: list[tuple[str, str]] = []
        for m in _OBD.finditer(line):
            rest = line[m.end():]
            if m.group(1).startswith("DTC_"):
                hits.append((m.group(1), rest))
                continue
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
            # Überschrift: steht direkt vor einem Code, oder sieht nach Steuergerät aus und ist keine Beschreibung
            nxt_code = i + 1 < len(lines) and _line_codes(lines[i + 1])
            mod = _is_module(line)
            if nxt_code and i not in used_as_desc and len(line) <= 80 and not re.search(r"\d{3,}\s*km", line, re.I) \
                    and not re.match(r"(schlecht|akzeptabel|kritisch|status|letztes)", line, re.I):
                module = mod or _clean(line).rstrip(":") or module
            elif mod and i not in used_as_desc:
                module = mod
            continue
        nxt_lines = []
        for j in range(i + 1, min(i + 6, len(lines))):
            ln = lines[j]
            # bis zum nächsten Code oder zur nächsten Überschrift (Zeile direkt vor einem Code)
            data_line = re.search(r"\d+\s*(km|mi)\b|^(schlecht|akzeptabel|kritisch|status\b)", ln, re.I)
            if _line_codes(ln) or (j + 1 < len(lines) and _line_codes(lines[j + 1]) and j > i + 1 and not data_line):
                break
            nxt_lines.append(ln)
        follow = " ".join(nxt_lines)
        for code, rest in hits:
            desc = _clean(rest)
            if len(desc) < 4 and i + 1 < len(lines) and not _line_codes(lines[i + 1]):
                desc = _clean(lines[i + 1])
                used_as_desc.add(i + 1)
            desc = re.sub(r"\b(status|zustand)\s*:?\s*\S+$", "", desc, flags=re.I).strip()
            desc = re.sub(r"\s+(aktiv|active|sporadisch|intermittent|statisch|passiv|passive|gespeichert|stored|schlecht|akzeptabel|kritisch)$", "",
                          desc, flags=re.I).strip()
            key = (code, module)
            if key in seen:
                continue
            seen.add(key)
            near = " ".join([line, *nxt_lines])
            km = re.search(r"(?:vorkommen|occurrence|kilometerstand)\D{0,20}(\d{1,3}(?:[.\s]\d{3})+|\d{3,7})\s*km", near, re.I)
            sev = re.search(r"\b(kritisch|critical|schlecht|severe|akzeptabel|moderate)\b", follow, re.I)
            out.append({"code": code, "description": desc or None, "module": module,
                        "status": _status(line + " " + follow),
                        "severity": {"critical": "kritisch", "severe": "schlecht", "moderate": "akzeptabel"}.get(
                            sev.group(1).lower(), sev.group(1).lower()) if sev else None,
                        "km": int(re.sub(r"\D", "", km.group(1))) if km else None})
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
        "min_odometer": None,
        "vin": vin,
        "carly": "carly" in text.lower(),
    }


def looks_like_report(text: str) -> bool:
    """Für Paperless: Diagnose-Bericht statt Rechnung?"""
    low = text.lower()
    if not ("carly" in low or "diagnose" in low or "fehlerspeicher" in low or "fehlercode" in low or "diagnostic" in low):
        return False
    return bool(_find_codes(text.splitlines()))
