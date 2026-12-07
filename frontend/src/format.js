// Anzeige-Helfer: deutsche Zahlen, Daten, Fälligkeiten
const nf = (d = 0) => new Intl.NumberFormat("de-DE", { maximumFractionDigits: d, minimumFractionDigits: d });

export const fmtKm = (km) => (km == null ? "–" : nf(0).format(Math.round(km)));
export const fmtNum = (v, d = 1) => (v == null ? "–" : nf(d).format(v));
export const fmtEur = (v, d = 2) =>
  v == null ? "–" : new Intl.NumberFormat("de-DE", { style: "currency", currency: "EUR", minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
export const parseDate = (iso) => (iso ? new Date(iso.length === 10 ? iso + "T00:00:00" : iso) : null);
export const fmtDate = (iso) => (iso ? parseDate(iso).toLocaleDateString("de-DE") : "–");
export const fmtDateShort = (iso) =>
  iso ? parseDate(iso).toLocaleDateString("de-DE", { day: "numeric", month: "short" }) : "–";
export const fmtMonth = (iso) =>
  iso ? parseDate(iso).toLocaleDateString("de-DE", { month: "long", year: "numeric" }) : "–";
export const fmtDateTime = (iso) =>
  iso ? parseDate(iso).toLocaleString("de-DE", { dateStyle: "medium", timeStyle: "short" }) : "–";
export const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

/** „in 3 Wochen“, „seit 5 Tagen“, „heute“ – für Fälligkeiten. */
export function relDays(days) {
  if (days == null) return null;
  const a = Math.abs(days);
  let t;
  if (a === 0) return "heute";
  if (a === 1) t = "1 Tag";
  else if (a < 14) t = `${a} Tagen`;
  else if (a < 60) t = `${Math.round(a / 7)} Wochen`;
  else if (a < 730) t = `${Math.round(a / 30.4)} Monaten`;
  else t = `${nf(1).format(a / 365.25)} Jahren`;
  if (days < 0) return `seit ${t}`;
  return `in ${t}`;
}

/** Ungefähre Zeitangabe für ein Prognosedatum: „Anfang März“, „Mitte Februar 2027“. */
export function roughDate(iso) {
  if (!iso) return null;
  const d = parseDate(iso);
  const part = d.getDate() <= 10 ? "Anfang" : d.getDate() <= 20 ? "Mitte" : "Ende";
  const month = d.toLocaleDateString("de-DE", { month: "long" });
  const y = d.getFullYear() !== new Date().getFullYear() ? ` ${d.getFullYear()}` : "";
  return `${part} ${month}${y}`;
}

export const STATUS_LABEL = { ok: "In Ordnung", soon: "Bald fällig", due: "Fällig", unknown: "Startpunkt fehlt", nointerval: "Intervall fehlt" };

/** Der wichtigste Satz zu einem Planpunkt: wann ist er dran? main = Zeitpunkt, sub = Rest in km und Tagen. */
export function dueText(it) {
  if (it.status === "nointerval") return { main: "Intervall fehlt", sub: "im Serviceplan nachsehen" };
  if (it.status === "unknown") return { main: "Startpunkt fehlt", sub: "letzte Erledigung eintragen" };
  const sub = [];
  if (it.km_left != null) sub.push(it.km_left <= 0 ? `${fmtKm(-it.km_left)} km überzogen` : `noch ${fmtKm(it.km_left)} km`);
  if (it.days_left != null && it.days_left > 0) sub.push(relDays(it.days_left));
  let main;
  if (it.status === "due") {
    if (it.days_left != null && it.days_left < 0) main = `Fällig seit ${relDays(it.days_left).replace("seit ", "")}`;
    else if (it.km_left != null && it.km_left <= 0) main = "Jetzt fällig";
    else main = "Heute fällig";
  } else if (it.effective_date) {
    const byKm = it.forecast_date && it.effective_date === it.forecast_date && it.effective_date !== it.due_date;
    main = byKm ? `~ ${roughDate(it.effective_date)}` : fmtMonthShort(it.effective_date);
  } else {
    main = it.km_left != null ? `noch ${fmtKm(it.km_left)} km` : "–";
  }
  return { main, sub: sub.join(" · ") || null };
}

function fmtMonthShort(iso) {
  const d = parseDate(iso);
  const sameYear = d.getFullYear() === new Date().getFullYear();
  return d.toLocaleDateString("de-DE", { day: "numeric", month: "long", ...(sameYear ? {} : { year: "numeric" }) });
}

export const intervalText = (it) => {
  const p = [];
  if (it.interval_km) p.push(`alle ${fmtKm(it.interval_km)} km`);
  if (it.interval_months) p.push(it.interval_months % 12 === 0 ? `${it.interval_months / 12 === 1 ? "jährlich" : `alle ${it.interval_months / 12} Jahre`}` : `alle ${it.interval_months} Monate`);
  return p.join(" oder ") || "kein Intervall";
};

export const safeUrl = (u) => {
  try {
    const p = new URL(u);
    return p.protocol === "http:" || p.protocol === "https:" ? p.href : null;
  } catch {
    return null;
  }
};

/** Kennzeichen „HH-TH 212“ in Ortskennung und Rest zerlegen. */
export function plateParts(plate) {
  if (!plate) return null;
  const p = plate.trim().toUpperCase().replace(/\s+/g, " ");
  const m = /^([A-ZÄÖÜ]{1,3})[-\s]+(.+)$/.exec(p);
  return m ? [m[1], m[2].replace(/-/g, " ")] : [p];
}
