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
  van: (
    <>
      <path d="M14 70 V56 Q14 47 24 45 L58 41 L88 18 Q92 15 98 15 H192 Q203 15 207 25 L218 52 Q226 55 226 64 V70" />
      <path d="M14 70 H38 M74 70 H156 M192 70 H226" />
      <path d="M64 41 L92 21 H130 V41 Z" opacity=".6" /><path d="M136 21 H188 Q196 21 199 28 L205 41 H136 Z" opacity=".6" />
    </>
  ),
  camper: (
    <>
      <path d="M12 70 V52 Q12 44 22 42 L44 38 L62 16 Q65 12 71 12 H206 Q216 12 218 22 L222 60 Q228 62 228 66 V70" />
      <path d="M74 12 L82 2 H196 L204 12" opacity=".7" />
      <path d="M12 70 H38 M74 70 H156 M192 70 H228" />
      <path d="M50 38 L66 18 H100 V38 Z" opacity=".6" /><path d="M108 20 H150 V38 H108 Z" opacity=".6" />
    </>
  ),
  car: (
    <>
      <path d="M10 68 V58 Q10 50 20 48 L60 42 L92 22 Q98 18 106 18 H162 Q172 18 180 26 L196 42 L220 47 Q230 50 230 60 V68" />
      <path d="M10 68 H38 M74 68 H156 M192 68 H230" />
      <path d="M70 42 L98 25 H128 V42 Z" opacity=".6" /><path d="M134 25 H160 Q166 25 171 30 L183 42 H134 Z" opacity=".6" />
    </>
  ),
  suv: (
    <>
      <path d="M12 68 V52 Q12 44 22 42 L54 38 L80 16 Q85 12 92 12 H176 Q186 12 192 22 L204 40 L222 44 Q230 47 230 56 V68" />
      <path d="M12 68 H38 M74 68 H156 M192 68 H230" />
      <path d="M62 38 L86 18 H124 V38 Z" opacity=".6" /><path d="M130 18 H174 Q181 18 185 24 L194 38 H130 Z" opacity=".6" />
    </>
  ),
};
const ART_FOR = { van: "van", transporter: "van", kombi: "van", camper: "camper", suv: "suv", limousine: "car", kleinwagen: "car", sonstiges: "car" };

export function VehicleArt({ body, className = "art" }) {
  const k = ART_FOR[body] ?? "car";
  return (
    <svg className={className} viewBox="0 0 240 88" fill="none" stroke="currentColor" strokeWidth="2.4"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {ART[k]}
      <circle cx="56" cy={k === "car" || k === "suv" ? 68 : 70} r="15" /><circle cx="56" cy={k === "car" || k === "suv" ? 68 : 70} r="6" />
      <circle cx="174" cy={k === "car" || k === "suv" ? 68 : 70} r="15" /><circle cx="174" cy={k === "car" || k === "suv" ? 68 : 70} r="6" />
    </svg>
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
