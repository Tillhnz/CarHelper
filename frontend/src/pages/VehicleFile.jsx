import { Fragment } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Loading, useLoad } from "../components/feedback.jsx";
import { Icon, Plate, Status } from "../components/ui.jsx";
import { STATUS_LABEL, dueText, fmtDate, fmtEur, fmtKm, fmtNum, intervalText } from "../format.js";

const SEASON = { sommer: "Sommer", winter: "Winter", ganzjahr: "Ganzjahr" };
const DTC = { open: "offen", fixed: "behoben", ignored: "ignoriert" };

/** Die Fahrzeugakte: druckfertige Geschichte für Verkauf, Werkstatt oder Versicherung. */
export default function VehicleFile() {
  const { id } = useParams();
  const { data, error } = useLoad(() => api.get(`/vehicles/${id}/file`), [id]);
  if (!data) return <Loading error={error} />;
  const v = data.vehicle;
  const c = data.costs;
  const unit = v.fuel === "elektro" ? "kWh" : "l";
  const facts = [
    ["Hersteller und Modell", [v.make, v.model, v.variant].filter(Boolean).join(" ")],
    ["Bauform, Antrieb", [v.body_label, v.fuel_label, v.transmission === "automatik" ? "Automatik" : "Schaltgetriebe"].join(", ")],
    ["Baujahr", v.year], ["Erstzulassung", v.first_registration && fmtDate(v.first_registration)],
    ["Leistung", v.power_kw && `${v.power_kw} kW (${Math.round(v.power_kw * 1.35962)} PS)`],
    ["Motorkennbuchstabe", v.engine_code], ["FIN", v.vin],
    ["Kilometerstand", v.odometer != null && `${fmtKm(v.odometer)} km (Stand ${fmtDate(v.odometer_date)})`],
    ["Im Besitz seit", v.purchase_date && `${fmtDate(v.purchase_date)}${v.purchase_km != null ? ` bei ${fmtKm(v.purchase_km)} km` : ""}`],
  ].filter(([, x]) => x);
  return (
    <div className="akte">
      <div className="actions no-print" style={{ marginTop: 0, marginBottom: "1rem" }}>
        <Link className="btn ghost" to={`/vehicles/${v.id}`}><Icon name="back" size={18} /> Zurück</Link>
        <button className="btn primary" onClick={() => window.print()}><Icon name="print" size={18} /> Drucken oder als PDF sichern</button>
      </div>
      <div className="sheet-paper">
      <div className="akte-head">
        <div>
          <p className="muted" style={{ margin: 0 }}>Fahrzeugakte · erstellt am {fmtDate(data.generated)}</p>
          <h1>{v.name}</h1>
        </div>
        <Plate plate={v.plate} size="lg" />
      </div>
      <dl className="kv" style={{ marginTop: "1.2rem" }}>
        {facts.map(([k, x]) => <Fragment key={k}><dt>{k}</dt><dd>{x}</dd></Fragment>)}
      </dl>

      <h2>Wartungsgeschichte</h2>
      {data.services.length === 0 ? <p className="muted">Keine Einträge.</p> : (
        <div className="table-wrap"><table className="data">
          <thead><tr><th>Datum</th><th className="r">km</th><th>Arbeiten</th><th>Werkstatt</th><th className="r">Kosten</th></tr></thead>
          <tbody>
            {data.services.map((s) => (
              <tr key={s.id}>
                <td>{fmtDate(s.date)}</td><td className="r">{s.odometer != null ? fmtKm(s.odometer) : "–"}</td>
                <td><strong>{s.title}</strong>{s.items.length > 0 && <div className="small muted">{s.items.map((i) => i.title).join(", ")}</div>}</td>
                <td>{s.workshop ?? "–"}</td><td className="r">{s.cost != null ? fmtEur(s.cost) : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}

      <h2>Stand des Wartungsplans</h2>
      <div className="table-wrap"><table className="data">
        <thead><tr><th>Punkt</th><th>Intervall</th><th>Zuletzt</th><th>Als Nächstes</th></tr></thead>
        <tbody>
          {data.plan.filter((it) => it.status !== "unknown" && it.status !== "nointerval" && it.key !== "insurance").map((it) => (
            <tr key={it.id}>
              <td>{it.title}</td><td>{intervalText(it)}</td>
              <td>{it.last_date ? `${fmtDate(it.last_date)}${it.last_km != null ? `, ${fmtKm(it.last_km)} km` : ""}` : "–"}</td>
              <td><Status status={it.status} label={it.status === "ok" || it.status === "soon" ? dueText(it).main : STATUS_LABEL[it.status]} /></td>
            </tr>
          ))}
        </tbody>
      </table></div>

      {data.tires.length > 0 && <>
        <h2>Reifen</h2>
        <div className="table-wrap"><table className="data">
          <thead><tr><th>Satz</th><th>Reifen</th><th>DOT</th><th className="r">gefahren</th><th className="r">Profil</th></tr></thead>
          <tbody>
            {data.tires.map((t) => (
              <tr key={t.id}>
                <td>{t.name} ({SEASON[t.season]}){t.mounted ? ", montiert" : ""}</td>
                <td>{[t.brand, t.model, t.size].filter(Boolean).join(" ") || "–"}</td>
                <td>{t.dot ?? "–"}</td><td className="r">{t.km != null ? `${fmtKm(t.km)} km` : "–"}</td>
                <td className="r">{t.tread_mm != null ? `${fmtNum(t.tread_mm)} mm` : "–"}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </>}

      {data.dtcs.length > 0 && <>
        <h2>Fehlercodes</h2>
        <div className="table-wrap"><table className="data">
          <thead><tr><th>Datum</th><th>Code</th><th>Beschreibung</th><th>Stand</th></tr></thead>
          <tbody>{data.dtcs.map((d) => <tr key={d.id}><td>{fmtDate(d.date)}</td><td>{d.code}</td><td>{d.description ?? "–"}</td><td>{DTC[d.status]}</td></tr>)}</tbody>
        </table></div>
      </>}

      <h2>Verbrauch und Kosten</h2>
      <dl className="kv">
        <dt>Durchschnittsverbrauch</dt><dd>{data.consumption.avg != null ? `${fmtNum(data.consumption.avg)} ${unit}/100 km aus ${data.fuel_count} Tankungen` : "–"}</dd>
        <dt>Tanken gesamt</dt><dd>{fmtEur(c.by_group.fuel)}</dd>
        <dt>Werkstatt und Wartung</dt><dd>{fmtEur(c.by_group.service)}</dd>
        <dt>Sonstige Kosten</dt><dd>{fmtEur(c.by_group.expense)}</dd>
        <dt>Laufende Kosten gesamt</dt><dd><strong>{fmtEur(c.all_time)}</strong></dd>
        {data.owned_km != null && <><dt>Gefahren im Besitz</dt><dd>{fmtKm(data.owned_km)} km</dd></>}
        {data.ownership?.value_loss != null && <><dt>Wertverlust</dt><dd>{fmtEur(data.ownership.value_loss)}</dd></>}
        {data.ownership?.per_km != null && <><dt>Gesamtkosten je km</dt><dd>{fmtEur(data.ownership.per_km)}</dd></>}
      </dl>
      <p className="muted small" style={{ marginTop: "2rem" }}>Erstellt mit CarHelper aus den Einträgen des Halters. Belege liegen beim Halter.</p>
      </div>
    </div>
  );
}
