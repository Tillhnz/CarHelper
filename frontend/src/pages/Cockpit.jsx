import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { Loading, useData, useLoad } from "../components/feedback.jsx";
import { Icon, Plakette, PLAKETTE_NAME, Plate, Segmented, Status, VehicleArt } from "../components/ui.jsx";
import { dueText, fmtDate, fmtDateShort, fmtEur, fmtKm, fmtMonth, fmtNum, intervalText, relDays } from "../format.js";

const SEASON = { sommer: "Sommerreifen", winter: "Winterreifen", ganzjahr: "Ganzjahresreifen" };

export default function Cockpit() {
  const [vid, setVid] = useState(null);
  const { data, error } = useLoad(() => api.get(`/cockpit${vid ? `?vehicle_id=${vid}` : ""}`), [vid]);
  if (!data) return <Loading error={error} />;
  if (!data.vehicle) return <Welcome />;
  const choose = (id) => { setVid(id); api.post(`/vehicles/${id}/select`).catch(() => {}); };
  const v = data.vehicle;
  return (
    <>
      {data.inbox_open > 0 && (
        <Link className="tile dark b-inbox" to="/inbox" style={{ marginBottom: "var(--gap)" }}>
          <span className="type-dot" style={{ background: "var(--sig)", color: "var(--sig-ink)" }}><Icon name="log" size={18} /></span>
          <span className="big">{data.inbox_open === 1 ? "1 Vorschlag im Eingang" : `${data.inbox_open} Vorschläge im Eingang`}</span>
          <span className="sub" style={{ marginLeft: "auto" }}>Prüfen</span>
        </Link>
      )}
    <div className="bento">
      <CarTile data={data} onChoose={choose} />
      <UrgentTile data={data} />
      <NextServiceTile data={data} />
      <HuTile data={data} />
      <ConsumptionTile data={data} />
      <CostTile data={data} />
      <ObdTile v={v} />
      <TireTile data={data} />
      <NextList data={data} />
      <RecentTile data={data} />
    </div>
    </>
  );
}

function Welcome() {
  const navigate = useNavigate();
  return (
    <div className="bento">
      <div className="tile dark b-car">
        <div className="name">Willkommen bei CarHelper</div>
        <VehicleArt body="van" />
        <div style={{ position: "relative", maxWidth: 440 }}>
          <p style={{ color: "var(--dark-mute)" }}>Leg dein Auto an. Der Wartungsplan entsteht passend zu Antrieb, Getriebe und Bauform, und jede Kilometer-Fälligkeit wird zu einem Datum.</p>
          <button className="btn primary" onClick={() => navigate("/vehicles/new")}>Erstes Fahrzeug anlegen</button>
        </div>
      </div>
    </div>
  );
}

function CarTile({ data, onChoose }) {
  const { capture } = useData();
  const v = data.vehicle;
  return (
    <div className="tile dark b-car">
      <div className="head">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "0.7rem", flexWrap: "wrap" }}>
            <Link to={`/vehicles/${v.id}`} className="name" style={{ textDecoration: "none" }}>{v.name}</Link>
            <Plate plate={v.plate} />
          </div>
          <div className="sub" style={{ marginTop: 4 }}>{[v.make, v.model, v.variant].filter(Boolean).join(" ") || v.body_label}</div>
        </div>
        {data.vehicles.length > 1 && (
          <div className="switch">
            {data.vehicles.length <= 3 ? (
              <Segmented label="Fahrzeug wechseln" value={v.id} onChange={onChoose} options={data.vehicles.map((x) => [x.id, x.name])} />
            ) : (
              <select aria-label="Fahrzeug wechseln" value={v.id} onChange={(e) => onChoose(Number(e.target.value))}>
                {data.vehicles.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
              </select>
            )}
          </div>
        )}
      </div>
      <VehicleArt body={v.body} icon={v.icon} />
      <div style={{ position: "relative" }}>
        <div className="label">Kilometerstand</div>
        {v.odometer != null ? (
          <>
            <div className="odo">{fmtKm(v.odometer)}<small>km</small></div>
            <div className="odo-meta">
              <span>Stand vom {fmtDate(v.odometer_date)}</span>
              {v.km_per_day != null && <span>ca. {fmtKm(v.km_per_day * 30.4)} km im Monat</span>}
              <button className="link" onClick={() => capture("reading", { vehicleId: v.id })}>Aktualisieren</button>
            </div>
          </>
        ) : (
          <div style={{ marginTop: 8 }}>
            <p className="sub">Ohne Kilometerstand kann CarHelper keine km-Fälligkeiten berechnen.</p>
            <button className="btn primary" onClick={() => capture("reading", { vehicleId: v.id })}>Kilometerstand eintragen</button>
          </div>
        )}
      </div>
    </div>
  );
}

function UrgentTile({ data }) {
  const { capture } = useData();
  const v = data.vehicle;
  const due = data.next.filter((i) => i.status === "due");
  const soon = data.next.filter((i) => i.status === "soon");
  if (due.length) {
    const it = due[0];
    return (
      <div className="tile sig b-wide tile-stack b-urgent">
        <div className="label">{due.length > 1 ? `Jetzt fällig · ${due.length} Punkte` : "Jetzt fällig"}</div>
        <div>
          <div className="big">{it.title}</div>
          <div className="sub">{dueText(it).main}{dueText(it).sub ? ` · ${dueText(it).sub}` : ""} · {intervalText(it)}</div>
        </div>
        <div><button className="btn white small" onClick={() => capture("service", { vehicleId: v.id, preset: { item_ids: [it.id] } })}><Icon name="check" size={16} /> Erledigt</button></div>
      </div>
    );
  }
  if (soon.length) {
    const it = soon[0];
    return (
      <div className="tile b-wide tile-stack b-urgent">
        <div className="label"><Status status="soon" /></div>
        <div><div className="big">{it.title}</div><div className="sub">{dueText(it).main}{dueText(it).sub ? ` · ${dueText(it).sub}` : ""}</div></div>
        <div><button className="btn small inverse" onClick={() => capture("service", { vehicleId: v.id, preset: { item_ids: [it.id] } })}><Icon name="check" size={16} /> Erledigt</button></div>
      </div>
    );
  }
  return (
    <div className="tile b-wide tile-stack b-urgent">
      <div className="label">Wartung</div>
      <div><div className="big">Alles im Plan</div><div className="sub">Nichts ist fällig oder bald fällig.</div></div>
      <div><Link className="link" to={`/vehicles/${v.id}`}>Wartungsplan ansehen</Link></div>
    </div>
  );
}

function NextServiceTile({ data }) {
  const v = data.vehicle;
  const it = data.next.find((i) => i.status !== "due" && i.km_left != null && i.km_left > 0);
  return (
    <Link className="tile tile-stack" to={`/vehicles/${v.id}`}>
      <div className="label">Nächster Service</div>
      {it ? (
        <>
          <div className="value">{fmtKm(it.km_left)}<small>km</small></div>
          <div className="sub">{it.title}{it.effective_date ? ` · ${dueText(it).main}` : ""}</div>
        </>
      ) : <div className="sub">Trag beim Ölwechsel den Kilometerstand ein, dann zählt CarHelper herunter.</div>}
    </Link>
  );
}

function HuTile({ data }) {
  const v = data.vehicle;
  const hu = data.hu;
  return (
    <Link className="tile tile-stack" to={hu?.id ? `/vehicles/${v.id}?item=${hu.id}` : `/vehicles/${v.id}`}>
      <div className="label">Hauptuntersuchung</div>
      {hu?.date ? (
        <div className="hu-row" style={{ display: "flex", alignItems: "center", gap: "0.8rem" }}>
          <Plakette year={hu.year} color={hu.color} size={62} />
          <div>
            <div style={{ fontWeight: 700, fontSize: "1.05rem", whiteSpace: "nowrap" }}>{fmtMonth(hu.date).split(" ")[0]} {hu.year}</div>
            {hu.status === "due" ? <Status status="due" label={`Fällig ${relDays(hu.days_left)}`} /> : <div className="sub">{relDays(hu.days_left)}</div>}
          </div>
        </div>
      ) : <div className="sub">Monat und Jahr von der Plakette eintragen</div>}
      {hu?.date && <div className="sub">Plakette {PLAKETTE_NAME[hu.color]}</div>}
    </Link>
  );
}

function Spark({ values }) {
  if (values.length < 3) return null;
  const lo = Math.min(...values), hi = Math.max(...values);
  const pts = values.map((y, i) => `${(i / (values.length - 1)) * 120},${hi === lo ? 15 : 27 - ((y - lo) / (hi - lo)) * 24}`).join(" ");
  return (
    <svg className="spark" viewBox="0 0 120 30" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={pts} fill="none" stroke="var(--series-1)" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

function ConsumptionTile({ data }) {
  const v = data.vehicle;
  const c = data.consumption;
  const unit = v.fuel === "elektro" ? "kWh" : "l";
  return (
    <Link className="tile tile-stack" to={`/vehicles/${v.id}/tanken`}>
      <div className="label">Verbrauch</div>
      {c.last != null ? (
        <>
          <div className="value">{fmtNum(c.last)}<small>{unit}/100</small></div>
          {c.spark.length >= 3 ? <Spark values={c.spark} /> : <div className="sub">Ø {fmtNum(c.avg)} gesamt</div>}
        </>
      ) : <div className="sub">erscheint nach zwei vollen Tankungen</div>}
    </Link>
  );
}

function CostTile({ data }) {
  const v = data.vehicle;
  const c = data.costs;
  return (
    <Link className="tile tile-stack" to={`/vehicles/${v.id}/kosten`}>
      <div className="label">Kosten im Monat</div>
      {c.last_12_months ? (
        <>
          <div className="value">{fmtEur(c.per_month, 0)}</div>
          <div className="sub">{c.per_km != null ? `${fmtEur(c.per_km)} je km` : "Schnitt der letzten 12 Monate"}</div>
        </>
      ) : <div className="sub">noch keine Kosten erfasst</div>}
    </Link>
  );
}

function ObdTile({ v }) {
  const o = v.obd;
  const volt = o.latest?.battery_v;
  const color = o.battery === "due" ? "var(--due)" : o.battery === "soon" ? "var(--soon)" : undefined;
  return (
    <Link className="tile tile-stack" to={`/vehicles/${v.id}/obd`}>
      <div className="label">{o.configured ? "Batterie" : "OBD"}</div>
      {!o.configured ? <div className="sub">Adapter verbinden, dann siehst du hier Bordspannung und Fahrten.</div>
        : volt != null ? (
          <>
            <div className="value" style={{ color }}>{fmtNum(volt, 2)}<small>V</small></div>
            <div className="sub">
              {o.battery === "due" ? "fast leer · jetzt laden" : o.battery === "soon" ? "schwach · bald laden" : o.running ? "Motor läuft" : "in Ordnung"}
              {!o.online && o.last_seen ? ` · ${fmtDateShort(o.last_seen)}` : ""}
            </div>
          </>
        ) : <div className="sub">wartet auf Daten</div>}
    </Link>
  );
}

function TireTile({ data }) {
  const v = data.vehicle;
  const t = data.tires;
  return (
    <Link className="tile tile-stack" to={`/vehicles/${v.id}/reifen`}>
      <div className="label">Reifen</div>
      {t ? (
        <>
          {t.tread_mm != null ? <div className="value">{fmtNum(t.tread_mm)}<small>mm</small></div> : <div className="value" style={{ fontSize: "1.5rem" }}>{SEASON[t.season]}</div>}
          <div className="sub">{t.status !== "ok" && t.notes[0] ? t.notes[0] : `${SEASON[t.season]}${t.km != null ? `, ${fmtKm(t.km)} km` : ""}`}</div>
        </>
      ) : <div className="sub">{data.tire_count ? "Kein Satz montiert" : "Reifensätze anlegen"}</div>}
    </Link>
  );
}

function NextList({ data }) {
  const { capture } = useData();
  const v = data.vehicle;
  const urgentId = data.next.find((i) => i.status === "due")?.id ?? data.next.find((i) => i.status === "soon")?.id;
  const rows = data.next.filter((i) => i.id !== urgentId);
  return (
    <div className="tile b-wide b-tall">
      <div className="section-head" style={{ margin: "0 0 0.3rem" }}>
        <div className="label">Als Nächstes</div>
        <Link className="link small" to={`/vehicles/${v.id}`}>Wartungsplan</Link>
      </div>
      <ul className="list-rows">
        {rows.map((it) => {
          const t = dueText(it);
          const open = it.status === "unknown" || it.status === "nointerval";
          return (
            <li key={it.id}>
              <span className={`dot ${it.status}`} />
              {open ? <Link className="t" to={`/vehicles/${v.id}?item=${it.id}`}>{it.title}</Link>
                : <button className="t" onClick={() => capture("service", { vehicleId: v.id, preset: { item_ids: [it.id] } })}>{it.title}</button>}
              <span className="r"><strong>{t.main}</strong>{t.sub && !open ? <> · {t.sub.split(" · ")[0]}</> : ""}</span>
            </li>
          );
        })}
        {data.dtc_first && (
          <li>
            <span className="dot soon" />
            <Link className="t" to={`/vehicles/${v.id}/fehler`}>Fehlercode {data.dtc_first.code}</Link>
            <span className="r">{data.dtc_open > 1 ? `${data.dtc_open} offen` : (data.dtc_first.description ?? "offen")}</span>
          </li>
        )}
      </ul>
    </div>
  );
}

const RECENT_ICON = { fuel: "fuel", service: "wrench", expense: "euro" };

function RecentTile({ data }) {
  const v = data.vehicle;
  return (
    <div className="tile dark b-wide b-tall">
      <div className="section-head" style={{ margin: "0 0 0.3rem" }}>
        <div className="label">Zuletzt</div>
        <Link className="link small" style={{ color: "var(--dark-ink)" }} to={`/log?vehicle=${v.id}`}>Logbuch</Link>
      </div>
      {data.recent.length === 0 ? <p className="sub">Noch nichts erfasst. Tanken, Werkstatt und Kosten erscheinen hier.</p> : (
        <ul className="list-rows">
          {data.recent.map((r, i) => (
            <li key={i}>
              <Icon name={RECENT_ICON[r.type]} size={18} style={{ color: "var(--dark-mute)" }} />
              <span className="t">{r.title}</span>
              <span className="r">{fmtDateShort(r.date)}{r.amount != null ? <> · <strong>{fmtEur(r.amount)}</strong></> : ""}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
