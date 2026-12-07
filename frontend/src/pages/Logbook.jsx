import { useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { Loading, useData, useLoad } from "../components/feedback.jsx";
import { Icon, Plate, Segmented } from "../components/ui.jsx";
import { fmtDate, fmtEur, fmtKm, fmtMonth } from "../format.js";

const TYPES = [["", "Alles"], ["fuel", "Tanken"], ["service", "Wartung"], ["expense", "Kosten"], ["reading", "km-Stand"], ["dtc", "Fehler"]];
const ICON = { fuel: "fuel", service: "wrench", expense: "euro", reading: "odo", dtc: "alert" };
const KIND = { fuel: "fuel", service: "service", expense: "expense", dtc: "dtc" };

export default function Logbook() {
  const [params, setParams] = useSearchParams();
  const vehicle = params.get("vehicle") ?? "";
  const type = params.get("type") ?? "";
  const { capture } = useData();
  const { data: vehicles } = useLoad(() => api.get("/vehicles"));
  const q = new URLSearchParams();
  if (vehicle) q.set("vehicle_id", vehicle);
  if (type) q.set("type", type);
  const { data, error } = useLoad(() => api.get(`/log?${q}`), [vehicle, type]);
  const setParam = (k, val) => { const p = new URLSearchParams(params); if (val) p.set(k, val); else p.delete(k); setParams(p, { replace: true }); };

  const open = async (r) => {
    if (!KIND[r.type]) return;
    const path = { fuel: `/vehicles/${r.vehicle_id}/fuel`, service: `/vehicles/${r.vehicle_id}/services`, expense: `/vehicles/${r.vehicle_id}/expenses`, dtc: `/vehicles/${r.vehicle_id}/dtcs` }[r.type];
    const list = await api.get(path);
    const entry = (Array.isArray(list) ? list : list.entries).find((e) => e.id === r.id);
    if (entry) capture(KIND[r.type], { vehicleId: r.vehicle_id, entry });
  };

  const groups = [];
  for (const r of data ?? []) {
    const m = r.date.slice(0, 7);
    if (!groups.length || groups[groups.length - 1].m !== m) groups.push({ m, rows: [] });
    groups[groups.length - 1].rows.push(r);
  }
  const multi = (vehicles?.length ?? 0) > 1;

  return (
    <>
      <div className="page-head"><div><h1>Logbuch</h1><p>Alles, was mit deinen Fahrzeugen passiert ist.</p></div></div>
      <div style={{ display: "flex", gap: "0.8rem", flexWrap: "wrap", marginBottom: "1.4rem", alignItems: "center" }}>
        <Segmented label="Art" value={type} onChange={(x) => setParam("type", x)} options={TYPES} />
        {multi && (
          <select aria-label="Fahrzeug" value={vehicle} onChange={(e) => setParam("vehicle", e.target.value)} style={{ width: "auto", minHeight: 36 }}>
            <option value="">Alle Fahrzeuge</option>
            {vehicles.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
        )}
      </div>
      {!data ? <Loading error={error} /> : data.length === 0 ? (
        <div className="empty"><h3>Noch nichts im Logbuch</h3><p>Tanken, Werkstatt und Kosten erscheinen hier, sobald du sie erfasst.</p>
          <button className="btn primary" onClick={() => capture()}>Erfassen</button></div>
      ) : groups.map((g) => (
        <section key={g.m} style={{ marginBottom: "1.6rem" }}>
          <h3 style={{ marginBottom: "0.4rem" }}>{fmtMonth(g.m + "-01")}</h3>
          <ul className="rows">
            {g.rows.map((r) => (
              <li key={`${r.type}-${r.id}`}>
                <button className="row" onClick={() => open(r)} disabled={!KIND[r.type]} style={{ cursor: KIND[r.type] ? "pointer" : "default" }}>
                  <span className="type-dot"><Icon name={ICON[r.type]} size={18} /></span>
                  <span className="main-col">
                    <span className="title">{r.title}</span>{r.detail && <span className="muted"> · {r.detail}</span>}
                    <span className="sub" style={{ display: "flex", gap: "0.6rem", alignItems: "center", flexWrap: "wrap" }}>
                      {fmtDate(r.date)}{r.odometer != null && <span className="num">{fmtKm(r.odometer)} km</span>}{r.sub && <span>{r.sub}</span>}
                      {multi && !vehicle && (r.plate ? <Plate plate={r.plate} size="sm" /> : <span>{r.vehicle_name}</span>)}
                    </span>
                  </span>
                  <span className="right amount">{r.amount != null ? fmtEur(r.amount) : ""}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
