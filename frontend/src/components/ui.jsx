import { useEffect, useRef, useState } from "react";
import { STATUS_LABEL, plateParts } from "../format.js";

// ---------- Symbole: schlichte Linien, 1.8 px, currentColor ----------

const P = {
  cockpit: "M4 15a8 8 0 1 1 16 0M12 15l4-5M3 19h18",
  car: "M5 16h14M3.5 16v-3.2L5.6 8A2 2 0 0 1 7.4 7h9.2a2 2 0 0 1 1.8 1l2.1 4.8V16M7 16v2M17 16v2M7.5 12.5h.01M16.5 12.5h.01M4 12h16",
  plus: "M12 5v14M5 12h14",
  log: "M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01",
  chart: "M4 20V4M4 20h16M8 16v-4M12 16V8M16 16v-6",
  gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 0 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 0 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 0 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 0 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
  fuel: "M4 20V6a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v14M3 20h12M14 9h2a2 2 0 0 1 2 2v5a1.5 1.5 0 0 0 3 0V8l-3-3M7 8h4",
  wrench: "M14.7 6.3a4 4 0 0 0-5.4 5.2L4 16.8V20h3.2l5.3-5.3a4 4 0 0 0 5.2-5.4l-2.5 2.5-2.3-.6-.6-2.3z",
  euro: "M17 6.5A6.5 6.5 0 1 0 17 17.5M5 10h9M5 14h9",
  odo: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM12 12l3.5-3.5M8 16h8",
  alert: "M12 4 2.5 20h19L12 4zM12 10v4M12 17h.01",
  tire: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 3v6M12 15v6M3 12h6M15 12h6",
  plug: "M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0V8zM12 17v4",
  check: "M5 12.5 10 17 19 7",
  back: "M15 5l-7 7 7 7",
  print: "M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z",
  battery: "M3 8h15v8H3zM21 11v2M6 11v2M10 11v2",
  inbox: "M4 13h4l2 3h4l2-3h4M4 13l2-8h12l2 8v6H4z",
  camera: "M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
  upload: "M12 16V4M7 9l5-5 5 5M4 16v4h16v-4",
  book: "M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h10",
  link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
};

export function Icon({ name, size = 20, ...rest }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>
      <path d={P[name]} />
    </svg>
  );
}

// ---------- Kennzeichen: schlichte Marke, Ortskennung und Rest mit Abstand ----------

export function Plate({ plate, size }) {
  const parts = plateParts(plate);
  if (!parts) return null;
  return <span className={`plate${size ? " " + size : ""}`} aria-label={`Kennzeichen ${plate}`}>{parts.join("-")}</span>;
}

// ---------- HU-Plakette: Kreis in der Jahresfarbe mit Jahr ----------

const PLAKETTE = {
  orange: ["#F07D1E", "#2A1300"], blau: ["#3B82D6", "#FFFFFF"], gelb: ["#F5D016", "#2A2300"],
  braun: ["#9A6A3F", "#FFF4E8"], rosa: ["#F2A2C0", "#3A0E1E"], gruen: ["#3FA65A", "#04210D"],
};
export const PLAKETTE_NAME = { orange: "orange", blau: "blau", gelb: "gelb", braun: "braun", rosa: "rosa", gruen: "grün" };

export function Plakette({ year, color, size = 64 }) {
  const [fill, ink] = PLAKETTE[color] || ["#bbb", "#111"];
  return (
    <span className="plakette" style={{ width: size, height: size, background: fill, color: ink, fontSize: size * 0.38 }}
      role="img" aria-label={`HU-Plakette ${PLAKETTE_NAME[color] || ""} ${year}`}>
      {String(year % 100).padStart(2, "0")}
    </span>
  );
}

// ---------- Fahrzeug als Strichzeichnung je Bauform ----------

const ART = {
  limousine: { y: 68, d: [
    "M10 68 V58 Q10 50 20 48 L60 42 L92 22 Q98 18 106 18 H162 Q172 18 180 26 L196 42 L220 47 Q230 50 230 60 V68",
    "M10 68 H38 M74 68 H156 M192 68 H230",
  ], w: ["M70 42 L98 25 H128 V42 Z", "M134 25 H160 Q166 25 171 30 L183 42 H134 Z"] },
  kombi: { y: 68, d: [
    "M10 68 V58 Q10 50 20 48 L58 42 L88 22 Q94 18 102 18 H206 Q214 18 218 26 L226 44 Q230 49 230 58 V68",
    "M10 68 H38 M74 68 H156 M192 68 H230",
  ], w: ["M66 42 L91 24 H126 V42 Z", "M132 24 H168 V42 H132 Z", "M174 24 H203 Q209 24 212 30 L217 42 H174 Z"] },
  kleinwagen: { y: 68, x: [75, 175], d: [
    "M35 68 V58 Q35 50 45 48 L77 42 L105 20 Q110 16 117 16 H171 Q181 16 187 26 L199 46 Q205 50 205 58 V68",
    "M35 68 H60 M90 68 H160 M190 68 H205",
  ], w: ["M84 42 L108 22 H137 V42 Z", "M143 22 H169 Q176 22 180 29 L187 42 H143 Z"] },
  sportwagen: { y: 68, x: [58, 182], d: [
    "M8 68 V60 Q8 54 18 52 L74 46 L110 28 Q118 24 128 24 H160 Q176 24 190 34 L214 48 Q230 52 232 60 V68",
    "M8 68 H43 M73 68 H167 M197 68 H232", "M212 46 L229 43",
  ], w: ["M86 46 L114 31 Q120 28 126 28 H150 V46 Z", "M156 28 H160 Q172 28 183 36 L195 46 H156 Z"] },
  suv: { y: 68, d: [
    "M12 68 V52 Q12 44 22 42 L54 38 L80 16 Q85 12 92 12 H176 Q186 12 192 22 L204 40 L222 44 Q230 47 230 56 V68",
    "M12 68 H38 M74 68 H156 M192 68 H230",
  ], w: ["M62 38 L86 18 H124 V38 Z", "M130 18 H174 Q181 18 185 24 L194 38 H130 Z"] },
  van: { y: 70, d: [
    "M14 70 V56 Q14 47 24 45 L58 41 L88 18 Q92 15 98 15 H192 Q203 15 207 25 L218 52 Q226 55 226 64 V70",
    "M14 70 H38 M74 70 H156 M192 70 H226",
  ], w: ["M64 41 L92 21 H130 V41 Z", "M136 21 H188 Q196 21 199 28 L205 41 H136 Z"] },
  transporter: { y: 70, d: [
    "M12 70 V54 Q12 46 22 44 L48 40 L66 14 Q69 9 76 9 H214 Q222 9 223 18 L226 62 Q228 64 228 66 V70",
    "M12 70 H38 M74 70 H156 M192 70 H228",
  ], w: ["M54 40 L70 16 H100 V40 Z"], thin: ["M108 14 V62"] },
  camper: { y: 70, d: [
    "M12 70 V52 Q12 44 22 42 L44 38 L62 16 Q65 12 71 12 H206 Q216 12 218 22 L222 60 Q228 62 228 66 V70",
    "M12 70 H38 M74 70 H156 M192 70 H228",
  ], w: ["M50 38 L66 18 H100 V38 Z", "M108 20 H150 V38 H108 Z"], thin: ["M74 12 L82 2 H196 L204 12"] },
};

export const VEHICLE_ICONS = {
  limousine: "Limousine", kombi: "Kombi", kleinwagen: "Kleinwagen", sportwagen: "Sportwagen",
  suv: "SUV", van: "Van / Bus", transporter: "Transporter", camper: "Camper",
};
const ART_FOR = { van: "van", transporter: "transporter", kombi: "kombi", camper: "camper", suv: "suv", limousine: "limousine", kleinwagen: "kleinwagen", sonstiges: "limousine" };
export const iconFor = (body, icon) => (icon && ART[icon] ? icon : ART_FOR[body] ?? "limousine");

export function VehicleArt({ body, icon, className = "art" }) {
  const a = ART[iconFor(body, icon)];
  const [x1, x2] = a.x ?? [56, 174];
  return (
    <svg className={className} viewBox="0 0 240 88" fill="none" stroke="currentColor" strokeWidth="2.4"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {a.d.map((d) => <path key={d} d={d} />)}
      {a.w.map((d) => <path key={d} d={d} opacity=".6" />)}
      {(a.thin ?? []).map((d) => <path key={d} d={d} opacity=".5" />)}
      {[x1, x2].map((x) => <g key={x}><circle cx={x} cy={a.y} r="15" /><circle cx={x} cy={a.y} r="6" /></g>)}
    </svg>
  );
}

/** Symbol fürs Fahrzeug wählen: alle Zeichnungen nebeneinander. */
export function IconPicker({ value, body, onChange }) {
  const current = iconFor(body, value);
  return (
    <div className="icon-picker" role="radiogroup" aria-label="Symbol">
      {Object.entries(VEHICLE_ICONS).map(([k, label]) => (
        <button key={k} type="button" role="radio" aria-checked={current === k} className={current === k ? "on" : ""}
          onClick={() => onChange(k)}>
          <VehicleArt icon={k} className="icon-art" />
          <span>{label}</span>
        </button>
      ))}
    </div>
  );
}

// ---------- Zustand (nie nur Farbe: immer mit Text) ----------

export function Status({ status, label }) {
  return <span className={`status ${status}`}>{label ?? STATUS_LABEL[status] ?? status}</span>;
}

// ---------- Blatt / Dialog ----------

export function Sheet({ title, onClose, children, labelledBy = "sheet-title" }) {
  const ref = useRef(null);
  useEffect(() => {
    const prev = document.activeElement;
    const onKey = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const first = ref.current?.querySelector("input, select, textarea, button:not(.sheet-close)");
    first?.focus({ preventScroll: true });
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      prev?.focus?.();
    };
  }, [onClose]);
  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="sheet" role="dialog" aria-modal="true" aria-labelledby={labelledBy} ref={ref}>
        <div className="sheet-head">
          <h2 id={labelledBy}>{title}</h2>
          <button className="sheet-close" onClick={onClose} aria-label="Schließen">×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

// ---------- Felder ----------

export function Field({ label, hint, children, className = "" }) {
  return (
    <label className={`field ${className}`}>
      <span>{label}</span>
      {children}
      {hint && <span className="hint">{hint}</span>}
    </label>
  );
}

export function UnitInput({ unit, ...props }) {
  return (
    <span className="unit">
      <input {...props} />
      <span>{unit}</span>
    </span>
  );
}

export function Segmented({ value, onChange, options, label }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map(([v, l]) => (
        <button type="button" key={v} aria-pressed={value === v} onClick={() => onChange(v)}>{l}</button>
      ))}
    </div>
  );
}

/** Formularzustand mit einfachem Setter: const [f, set] = useForm({...}); set("km")(e) */
export function useForm(initial) {
  const [f, setF] = useState(initial);
  const set = (key) => (e) => {
    const v = e && e.target ? (e.target.type === "checkbox" ? e.target.checked : e.target.value) : e;
    setF((old) => ({ ...old, [key]: v }));
  };
  return [f, set, setF];
}

export const numOrNull = (v) => (v === "" || v == null ? null : Number(String(v).replace(",", ".")));
export const strOrNull = (v) => (v == null || String(v).trim() === "" ? null : String(v).trim());
