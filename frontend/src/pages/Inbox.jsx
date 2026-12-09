import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { Loading, toast, useData, useLoad } from "../components/feedback.jsx";
import { Icon, Plate, Segmented, Status } from "../components/ui.jsx";
import { fmtDate, fmtDateTime, fmtEur, fmtKm, fmtNum, safeUrl } from "../format.js";

const KIND = { fuel: ["fuel", "Tankung"], service: ["wrench", "Werkstatt"], expense: ["euro", "Kosten"], vehicle: ["car", "Fahrzeugdaten"], diagnosis: ["alert", "Diagnose"] };
const SOURCE = { paperless: "aus Paperless", obd: "vom OBD-Adapter", ha: "aus Home Assistant", scan: "aus dem Scan" };
const FIELD_LABEL = { plate: "Kennzeichen", vin: "FIN", first_registration: "Erstzulassung", year: "Baujahr", make: "Marke", fuel: "Antrieb", power_kw: "Leistung (kW)", body: "Bauform" };

/** Was fehlt, damit der Vorschlag ohne Formular übernommen werden kann? */
function missing(s) {
  const d = s.data || {};
  if (!s.vehicle_id) return "Fahrzeug";
  if (s.kind === "fuel") return d.odometer == null ? "Kilometerstand" : !d.liters ? "Menge" : null;
  if (s.kind === "expense") return !d.amount ? "Betrag" : null;
  if (s.kind === "service") return !d.date ? "Datum" : null;
  return null;
}

const de = (x) => (typeof x === "number" && !Number.isInteger(x) ? String(x).replace(".", ",") : x);

export function presetFrom(s) {
  const raw = s.data || {};
  const d = Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, de(v)]));
  if (s.kind === "fuel") return { date: d.date, odometer: d.odometer, liters: d.liters, total_cost: d.total_cost, station: d.station, full: d.full };
  if (s.kind === "service") return { date: d.date, odometer: d.odometer, title: d.title, workshop: d.workshop, cost: d.cost, item_keys: d.item_keys, document_url: s.document_url };
  if (s.kind === "expense") return { date: d.date, category: d.category, amount: d.amount, document_url: s.document_url };
  return {};
}

export default function Inbox() {
  const [status, setStatus] = useState("open");
  const { capture, bump } = useData();
  const { data, error, reload } = useLoad(() => Promise.all([api.get(`/inbox?status=${status}`), api.get("/vehicles")]), [status]);
  if (!data) return <Loading error={error} />;
  const [items, vehicles] = data;

  const accept = async (s, vehicleId) => {
    try {
      await api.post(`/inbox/${s.id}/accept`, { vehicle_id: vehicleId ?? s.vehicle_id });
      toast("Übernommen", { detail: s.title });
      bump();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const dismiss = async (s) => {
    await api.post(`/inbox/${s.id}/dismiss`);
    toast("Verworfen");
    reload();
  };
  const reopen = async (s) => { await api.post(`/inbox/${s.id}/reopen`); reload(); };
  const review = (s) => capture(s.kind, { vehicleId: s.vehicle_id, preset: presetFrom(s), suggestionId: s.id });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Eingang</h1>
          <p>Was CarHelper aus Belegen, dem OBD-Adapter und Home Assistant erkannt hat. Eindeutiges übernimmt es selbst.</p>
        </div>
        <Segmented label="Anzeigen" value={status} onChange={setStatus} options={[["open", "Offen"], ["accepted", "Übernommen"], ["dismissed", "Verworfen"]]} />
      </div>
      {items.length === 0 ? (
        <div className="empty">
          <h3>{status === "open" ? "Nichts zu prüfen" : "Hier ist noch nichts"}</h3>
          <p>{status === "open" ? "Neue Belege und erkannte Tankungen erscheinen hier." : ""}</p>
          {status === "open" && <Link className="btn" to="/settings">Verbindungen einrichten</Link>}
        </div>
      ) : (
        <div className="inbox-grid">
          {items.map((s) => {
            const gap = missing(s);
            const [icon, label] = KIND[s.kind] ?? ["log", s.kind];
            return (
              <div key={s.id} className="tile inbox-item">
                <div className="inbox-top">
                  <span className="type-dot"><Icon name={icon} size={18} /></span>
                  <div style={{ minWidth: 0 }}>
                    <div className="label">{label} {SOURCE[s.source] ?? ""}</div>
                    <div className="inbox-title">{s.title}</div>
                  </div>
                  {s.plate ? <Plate plate={s.plate} /> : s.vehicle_name ? <span className="plate">{s.vehicle_name}</span> : null}
                </div>

                <Details s={s} />

                {s.notes.length > 0 && (
                  <div className="inbox-notes">
                    {s.notes.map((n) => <Status key={n} status={/fehlt|nicht erkannt|prüfen/i.test(n) ? "soon" : "unknown"} label={n} />)}
                  </div>
                )}

                {status === "open" ? (
                  <div className="actions" style={{ marginTop: "auto" }}>
                    {s.kind === "vehicle" ? (
                      <VehicleAccept s={s} vehicles={vehicles} onAccept={accept} />
                    ) : s.kind === "diagnosis" ? (
                      <VehicleAccept s={s} vehicles={vehicles} onAccept={accept} label="Codes übernehmen" />
                    ) : gap ? (
                      <button className="btn primary" onClick={() => review(s)}>{gap} ergänzen</button>
                    ) : (
                      <>
                        <button className="btn primary" onClick={() => accept(s)}><Icon name="check" size={16} /> Übernehmen</button>
                        <button className="btn" onClick={() => review(s)}>Prüfen</button>
                      </>
                    )}
                    {s.document_url && safeUrl(s.document_url) && <a className="btn ghost" href={safeUrl(s.document_url)} target="_blank" rel="noreferrer">Beleg</a>}
                    <span className="spacer" />
                    <button className="btn ghost" onClick={() => dismiss(s)}>Verwerfen</button>
                  </div>
                ) : (
                  <div className="actions" style={{ marginTop: "auto" }}>
                    <span className="sub">{fmtDateTime(s.created_at)}</span>
                    <span className="spacer" />
                    {s.status === "dismissed" && <button className="btn small" onClick={() => reopen(s)}>Wieder öffnen</button>}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}

function Details({ s }) {
  const d = s.data || {};
  const rows = [];
  if (s.kind === "fuel") {
    rows.push(["Datum", fmtDate(d.date)], ["Kilometerstand", d.odometer != null ? `${fmtKm(d.odometer)} km` : "–"],
      ["Menge", d.liters ? `${fmtNum(d.liters, 2)} l` : "–"], ["Betrag", d.total_cost != null ? fmtEur(d.total_cost) : "–"]);
    if (d.level_before != null) rows.push(["Füllstand", `${d.level_before} % → ${d.level_after} %`]);
    if (d.station) rows.push(["Tankstelle", d.station]);
  } else if (s.kind === "service") {
    rows.push(["Datum", fmtDate(d.date)], ["Kilometerstand", d.odometer != null ? `${fmtKm(d.odometer)} km` : "–"], ["Betrag", d.cost != null ? fmtEur(d.cost) : "–"]);
    if (d.workshop) rows.push(["Werkstatt", d.workshop]);
    if (d.item_keys?.length) rows.push(["Erkannt", `${d.item_keys.length} Punkte im Wartungsplan`]);
    if (d.next_hu) rows.push(["Nächste HU", d.next_hu.split("-").reverse().join("/")]);
  } else if (s.kind === "expense") {
    rows.push(["Datum", fmtDate(d.date)], ["Betrag", d.amount != null ? fmtEur(d.amount) : "–"]);
    if (d.recurring_months) rows.push(["Wiederholung", d.recurring_months === 12 ? "jährlich, wird angelegt" : `alle ${d.recurring_months} Monate`]);
  } else if (s.kind === "diagnosis") {
    rows.push(["Datum", fmtDate(d.date)], ["Kilometerstand", d.odometer != null ? `${fmtKm(d.odometer)} km` : "–"]);
    (d.codes || []).slice(0, 6).forEach((c) => rows.push([c.code, c.description || c.module || ""]));
    if ((d.codes || []).length > 6) rows.push(["…", `${d.codes.length - 6} weitere`]);
  } else if (s.kind === "vehicle") {
    Object.entries(d).forEach(([k, v]) => FIELD_LABEL[k] && rows.push([FIELD_LABEL[k], k === "first_registration" ? fmtDate(v) : String(v)]));
  }
  return (
    <dl className="kv inbox-kv">
      {rows.map(([k, v]) => <div key={k} style={{ display: "contents" }}><dt>{k}</dt><dd>{v}</dd></div>)}
    </dl>
  );
}

function VehicleAccept({ s, vehicles, onAccept, label = "Leere Felder füllen" }) {
  const active = vehicles.filter((v) => !v.sold);
  const [vid, setVid] = useState(s.vehicle_id ?? active[0]?.id);
  return (
    <>
      {active.length > 1 && (
        <select aria-label="Fahrzeug" value={vid ?? ""} onChange={(e) => setVid(Number(e.target.value))} style={{ width: "auto" }}>
          {active.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
        </select>
      )}
      <button className="btn primary" disabled={!vid} onClick={() => onAccept(s, vid)}>{label}</button>
    </>
  );
}
