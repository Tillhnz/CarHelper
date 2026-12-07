import { useEffect, useState } from "react";
import { api } from "../api.js";
import { LineChart, StackedBars } from "../components/charts.jsx";
import { Loading, useLoad } from "../components/feedback.jsx";
import { Segmented } from "../components/ui.jsx";
import { fmtDate, fmtDateShort, fmtEur, fmtKm, fmtNum } from "../format.js";

const SERIES = [
  { key: "fuel", label: "Tanken", color: "var(--series-1)" },
  { key: "service", label: "Werkstatt", color: "var(--series-2)" },
  { key: "expense", label: "Sonstiges", color: "var(--series-3)" },
];
const MONTH = (m) => new Date(m + "-01T00:00:00").toLocaleDateString("de-DE", { month: "short" }).replace(".", "");
const MONTH_LONG = (m) => new Date(m + "-01T00:00:00").toLocaleDateString("de-DE", { month: "long", year: "numeric" });

export default function Stats() {
  const { data: vehicles, error: vErr } = useLoad(() => api.get("/vehicles"));
  const [vid, setVid] = useState(null);
  const [months, setMonths] = useState(12);
  useEffect(() => { if (vehicles?.length && vid == null) setVid((vehicles.find((v) => !v.sold) ?? vehicles[0]).id); }, [vehicles, vid]);
  const { data, error } = useLoad(() => (vid ? api.get(`/stats/${vid}?months=${months}`) : Promise.resolve(null)), [vid, months]);
  if (!vehicles) return <Loading error={vErr} />;
  if (!vehicles.length) return <div className="empty"><h3>Noch keine Daten</h3><p>Leg ein Fahrzeug an und erfasse Tankungen und Kosten.</p></div>;
  const v = vehicles.find((x) => x.id === vid);
  const unit = v?.fuel === "elektro" ? "kWh" : "l";
  return (
    <>
      <div className="page-head">
        <div><h1>Auswertung</h1></div>
        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          {vehicles.length > 1 && (
            <select aria-label="Fahrzeug" value={vid ?? ""} onChange={(e) => setVid(Number(e.target.value))} style={{ width: "auto" }}>
              {vehicles.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
            </select>
          )}
          <Segmented label="Zeitraum" value={months} onChange={setMonths} options={[[12, "12 Monate"], [24, "24 Monate"]]} />
        </div>
      </div>
      {!data ? <Loading error={error} /> : <StatsBody data={data} unit={unit} />}
    </>
  );
}

function StatsBody({ data, unit }) {
  const c = data.costs;
  const rows = data.monthly.map((m) => ({ x: MONTH(m.month), label: MONTH_LONG(m.month) + (m.km != null ? ` · ${fmtKm(m.km)} km` : ""), values: m }));
  const any = data.monthly.some((m) => m.total > 0);
  const segs = data.consumption.segments;
  const pts = segs.map((s) => ({ x: fmtDateShort(s.date), label: fmtDate(s.date), y: s.l_per_100, sub: `${fmtKm(s.distance)} km` }));
  const kmMonths = data.monthly.filter((m) => m.km != null);
  return (
    <>
      <div className="stat-strip">
        <div><span className="label">Kosten, 12 Monate</span><span className="value">{fmtEur(c.last_12_months, 0)}</span></div>
        <div><span className="label">Je Kilometer</span><span className="value">{c.per_km != null ? fmtEur(c.per_km) : "–"}</span></div>
        <div><span className="label">Gefahren, 12 Monate</span><span className="value">{c.km_12_months != null ? `${fmtKm(c.km_12_months)} km` : "–"}</span></div>
        <div><span className="label">Verbrauch Ø</span><span className="value">{data.consumption.avg != null ? `${fmtNum(data.consumption.avg)} ${unit}` : "–"}</span></div>
      </div>
      <section className="panel">
        <h2 style={{ marginBottom: "0.8rem" }}>Kosten je Monat</h2>
        {any ? <StackedBars rows={rows} series={SERIES} format={(x) => fmtEur(x, 0)} label="Kosten je Monat nach Art" />
          : <p className="muted">Noch keine Kosten im Zeitraum.</p>}
        {any && (
          <details className="more" style={{ marginTop: "0.8rem" }}>
            <summary>Als Tabelle</summary>
            <div className="table-wrap">
              <table className="data">
                <thead><tr><th>Monat</th><th className="r">Tanken</th><th className="r">Werkstatt</th><th className="r">Sonstiges</th><th className="r">Summe</th><th className="r">km</th></tr></thead>
                <tbody>{data.monthly.map((m) => (
                  <tr key={m.month}><td>{MONTH_LONG(m.month)}</td><td className="r">{fmtEur(m.fuel, 0)}</td><td className="r">{fmtEur(m.service, 0)}</td>
                    <td className="r">{fmtEur(m.expense, 0)}</td><td className="r"><strong>{fmtEur(m.total, 0)}</strong></td><td className="r">{m.km != null ? fmtKm(m.km) : "–"}</td></tr>
                ))}</tbody>
              </table>
            </div>
          </details>
        )}
      </section>
      <section className="panel">
        <h2 style={{ marginBottom: "0.8rem" }}>Verbrauch</h2>
        {pts.length >= 2 ? <LineChart points={pts} unit={`${unit}/100 km`} format={(x) => fmtNum(x)} label="Verbrauch von voll zu voll" />
          : <p className="muted">Der Verlauf erscheint ab drei vollen Tankungen.</p>}
      </section>
      {kmMonths.length >= 3 && (
        <section className="panel">
          <h2 style={{ marginBottom: "0.8rem" }}>Fahrleistung je Monat</h2>
          <StackedBars rows={kmMonths.map((m) => ({ x: MONTH(m.month), label: MONTH_LONG(m.month), values: { km: m.km } }))}
            series={[{ key: "km", label: "Kilometer", color: "var(--series-1)" }]} format={(x) => `${fmtKm(x)} km`} label="Gefahrene Kilometer je Monat" />
          <p className="muted small">Zwischen zwei bekannten Kilometerständen gleichmäßig verteilt.</p>
        </section>
      )}
    </>
  );
}
