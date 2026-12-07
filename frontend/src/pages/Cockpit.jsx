import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { Loading, useData, useLoad } from "../components/feedback.jsx";
import { Icon, Plakette, PLAKETTE_NAME, Plate, Segmented, Status } from "../components/ui.jsx";
import { dueText, fmtDate, fmtDateShort, fmtEur, fmtKm, fmtMonth, fmtNum, intervalText, relDays } from "../format.js";
import { useState } from "react";

const SEASON = { sommer: "Sommerreifen", winter: "Winterreifen", ganzjahr: "Ganzjahresreifen" };
const TYPE_ICON = { fuel: "fuel", service: "wrench", expense: "euro" };

export default function Cockpit() {
  const [vid, setVid] = useState(null);
  const { data, error } = useLoad(() => api.get(`/cockpit${vid ? `?vehicle_id=${vid}` : ""}`), [vid]);
  if (!data) return <Loading error={error} />;
  if (!data.vehicle) return <Welcome />;

  const v = data.vehicle;
  const choose = (id) => { setVid(id); api.post(`/vehicles/${id}/select`).catch(() => {}); };
  return (
    <>
      <div className="cockpit-head">
        <Plate plate={v.plate} size="lg" />
        <div>
          <h1>{v.name}</h1>
          <span className="muted">{[v.make, v.model, v.variant].filter(Boolean).join(" ") || v.body_label}</span>
        </div>
        {data.vehicles.length > 1 && (
          <div className="switch">
            {data.vehicles.length <= 3 ? (
              <Segmented label="Fahrzeug wechseln" value={v.id} onChange={choose}
                options={data.vehicles.map((x) => [x.id, x.name])} />
            ) : (
              <select aria-label="Fahrzeug wechseln" value={v.id} onChange={(e) => choose(Number(e.target.value))}>
                {data.vehicles.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
              </select>
            )}
          </div>
        )}
      </div>

      <Odometer v={v} />
      <Alerts data={data} />

      <div className="cockpit-grid">
        <section className="area-next" aria-labelledby="next-h">
          <div className="section-head">
            <h2 id="next-h">Als Nächstes</h2>
            <Link to={`/vehicles/${v.id}`}>Ganzer Wartungsplan</Link>
          </div>
          <NextList items={data.next} vehicle={v} />
        </section>
        <div className="area-gauges"><Gauges data={data} /></div>
        {data.recent.length > 0 && (
          <section className="area-recent">
            <div className="section-head"><h2>Zuletzt</h2><Link to={`/log?vehicle=${v.id}`}>Logbuch</Link></div>
            <ul className="rows">
              {data.recent.map((r, i) => (
                <li key={i} className="row">
                  <span className="type-dot"><Icon name={TYPE_ICON[r.type]} size={18} /></span>
                  <span className="main-col"><span className="title">{r.title}</span><br /><span className="sub">{fmtDate(r.date)}</span></span>
                  <span className="right amount">{r.amount != null ? fmtEur(r.amount) : ""}</span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}

function Welcome() {
  const navigate = useNavigate();
  return (
    <div style={{ maxWidth: 620, margin: "3rem auto" }}>
      <h1>Willkommen bei CarHelper</h1>
      <p className="muted" style={{ fontSize: "1.1rem", marginTop: "0.8rem" }}>
        Leg dein Auto an. CarHelper erstellt einen Wartungsplan, der zu Antrieb, Getriebe und Bauform passt, und rechnet
        jede Kilometer-Fälligkeit aus deiner Fahrleistung in ein Datum um.
      </p>
      <button className="btn primary" style={{ marginTop: "1rem" }} onClick={() => navigate("/vehicles/new")}>Erstes Fahrzeug anlegen</button>
    </div>
  );
}

function Odometer({ v }) {
  const { capture } = useData();
  if (v.odometer == null) {
    return (
      <div className="alert info" style={{ marginBottom: "2rem" }}>
        <Icon name="odo" />
        <div><strong>Kilometerstand fehlt</strong>Ohne ihn kann CarHelper Kilometer-Fälligkeiten nicht berechnen.
          <div><button className="link" onClick={() => capture("reading", { vehicleId: v.id })}>Kilometerstand eintragen</button></div></div>
      </div>
    );
  }
  const stale = v.odometer_date && (Date.now() - new Date(v.odometer_date)) / 864e5 > 30;
  return (
    <div className="odo">
      <span className="odo-value">{fmtKm(v.odometer)}</span><span className="odo-unit">km</span>
      <div className="odo-meta">
        <span>Stand vom {fmtDate(v.odometer_date)}{stale ? " – mehr als einen Monat alt" : ""}</span>
        {v.km_per_day != null && <span>ca. {fmtKm(v.km_per_day * 30.4)} km im Monat</span>}
        <button className="link" onClick={() => capture("reading", { vehicleId: v.id })}>Aktualisieren</button>
      </div>
    </div>
  );
}

function Alerts({ data }) {
  const v = data.vehicle;
  const out = [];
  if (v.obd?.battery === "due" || v.obd?.battery === "soon") {
    const volt = v.obd.latest?.battery_v;
    out.push(
      <div key="bat" className={`alert${v.obd.battery === "soon" ? " soon" : ""}`}>
        <Icon name="battery" />
        <div><strong>Batterie {v.obd.battery === "due" ? "fast leer" : "schwach"}: {fmtNum(volt, 2)} V</strong>
          {v.obd.battery === "due" ? "Startprobleme möglich. Jetzt laden oder fahren." : "Ruhespannung unter 12,2 V. Bald laden oder eine längere Strecke fahren."}</div>
      </div>,
    );
  }
  if (data.dtc_open > 0) {
    out.push(
      <div key="dtc" className="alert soon">
        <Icon name="alert" />
        <div><strong>{data.dtc_open === 1 ? "Offener Fehlercode" : `${data.dtc_open} offene Fehlercodes`}</strong>
          {data.dtc_first && <span className="num">{data.dtc_first.code}{data.dtc_first.description ? ` – ${data.dtc_first.description}` : ""}. </span>}
          <Link to={`/vehicles/${v.id}/fehler`}>Ansehen</Link></div>
      </div>,
    );
  }
  return out;
}

function NextList({ items, vehicle }) {
  const { capture } = useData();
  if (!items.length) {
    return (
      <div className="empty">
        <h3>Noch kein Wartungsplan</h3>
        <p>Leg Planpunkte an oder übernimm den Standardplan.</p>
        <Link className="btn" to={`/vehicles/${vehicle.id}`}>Wartungsplan öffnen</Link>
      </div>
    );
  }
  return (
    <ul className="due-list">
      {items.map((it) => {
        const t = dueText(it);
        return (
          <li key={it.id} className={`due-row${it.status === "due" ? " is-due" : ""}`}>
            <span className="title">{it.title}</span>
            <span className="when"><strong>{t.main}</strong></span>
            <span className="meta">
              <Status status={it.status} />
              {t.sub && <span className="num">{t.sub}</span>}
              {it.status !== "nointerval" && it.status !== "unknown" && <span>{intervalText(it)}</span>}
              {(it.status === "due" || it.status === "soon") && (
                <button className="btn small quick" onClick={() => capture("service", { vehicleId: vehicle.id, preset: { item_ids: [it.id] } })}>
                  <Icon name="check" size={16} /> Erledigt
                </button>
              )}
              {(it.status === "unknown" || it.status === "nointerval") && (
                <Link className="quick" to={`/vehicles/${vehicle.id}?item=${it.id}`}>Eintragen</Link>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function Gauges({ data }) {
  const v = data.vehicle;
  const hu = data.hu;
  const cons = data.consumption;
  const c = data.costs;
  const t = data.tires;
  const unit = v.fuel === "elektro" ? "kWh" : "l";
  return (
    <aside className="gauges" aria-label="Zustand">
      {hu?.date ? (
        <Link className="hu-block gauge" to={`/vehicles/${v.id}`} style={{ display: "flex" }}>
          <Plakette year={hu.year} month={hu.month} color={hu.color} size={92} />
          <div>
            <div className="label">Hauptuntersuchung</div>
            <div className="value">{fmtMonth(hu.date)}</div>
            <div className="sub">{hu.status === "due" ? <Status status="due" label={`Fällig ${relDays(hu.days_left)}`} /> : relDays(hu.days_left)}</div>
            <div className="sub">Plakette {PLAKETTE_NAME[hu.color]}</div>
          </div>
        </Link>
      ) : (
        <Link className="gauge" to={`/vehicles/${v.id}`}>
          <span className="label">Hauptuntersuchung</span>
          <span className="value"><small>Termin von der Plakette eintragen</small></span>
        </Link>
      )}
      <Link className="gauge" to={`/vehicles/${v.id}/tanken`}>
        <span className="label">Verbrauch</span>
        <span className="side num muted small">{cons.avg != null ? `Ø ${fmtNum(cons.avg)} gesamt` : ""}</span>
        <span className="value">{cons.last != null ? <>{fmtNum(cons.last)} <small>{unit}/100 km</small></> : <small>nach zwei vollen Tankungen</small>}</span>
      </Link>
      <Link className="gauge" to={`/vehicles/${v.id}/kosten`}>
        <span className="label">Kosten, letzte 12 Monate</span>
        <span className="side num muted small">{c.per_km != null ? `${fmtEur(c.per_km)} je km` : ""}</span>
        <span className="value">{c.last_12_months ? <>{fmtEur(c.per_month, 0)} <small>im Monat</small></> : <small>noch keine Kosten</small>}</span>
      </Link>
      <Link className="gauge" to={`/vehicles/${v.id}/reifen`}>
        <span className="label">Reifen</span>
        {t && <span className="side"><Status status={t.status} label={t.status === "ok" ? "In Ordnung" : "Prüfen"} /></span>}
        <span className="value">{t ? <>{SEASON[t.season]} {t.tread_mm != null && <small>{fmtNum(t.tread_mm)} mm</small>}</> : <small>{data.tire_count ? "kein Satz montiert" : "Reifensätze anlegen"}</small>}</span>
        {t?.notes?.[0] && <span className="sub" style={{ gridColumn: "1 / -1" }}>{t.notes[0]}</span>}
      </Link>
      <Link className="gauge" to={`/vehicles/${v.id}/obd`}>
        <span className="label">OBD</span>
        {v.obd.configured && <span className="side small muted">{v.obd.online ? (v.obd.running ? "Motor läuft" : "verbunden") : v.obd.last_seen ? `zuletzt ${fmtDateShort(v.obd.last_seen)}` : "wartet auf Daten"}</span>}
        <span className="value">
          {!v.obd.configured ? <small>Adapter verbinden</small> : v.obd.latest?.battery_v != null
            ? <>{fmtNum(v.obd.latest.battery_v, 2)} <small>V Bordspannung</small></> : <small>noch keine Werte</small>}
        </span>
      </Link>
    </aside>
  );
}
