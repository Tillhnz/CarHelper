import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { Link, NavLink, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { LineChart } from "../components/charts.jsx";
import { Loading, toast, useData, useLoad } from "../components/feedback.jsx";
import { EXPENSE_CATEGORIES } from "../components/forms.jsx";
import { Field, Icon, Plate, Segmented, Sheet, Status, UnitInput, VehicleArt, numOrNull, strOrNull, useForm } from "../components/ui.jsx";
import { dueText, fmtDate, fmtDateShort, fmtDateTime, fmtEur, fmtKm, fmtNum, intervalText, safeUrl, today } from "../format.js";
import { VehicleFields, vehicleBody, vehicleState } from "./Vehicles.jsx";
import ScanButton, { applyScan } from "../components/Scan.jsx";
import { HaMapping, RecurringSection } from "./VehicleExtras.jsx";
import SharePanel from "../components/SharePanel.jsx";
import { ModelPlanSheet } from "../components/ModelPicker.jsx";
import DiagnosisImport from "../components/DiagnosisImport.jsx";
const TripsTab = lazy(() => import("./Trips.jsx")); // Karte (Leaflet) nur laden, wenn gebraucht

const TABS = [
  ["", "Wartung"], ["tanken", "Tanken"], ["kosten", "Kosten"], ["fahrten", "Fahrten"], ["reifen", "Reifen"], ["fehler", "Fehlercodes"], ["obd", "OBD"], ["daten", "Daten"],
];

// Auf schmalen Bildschirmen scrollt die Tab-Leiste; der aktive Tab soll sichtbar sein.
function keepActiveTabVisible(nav) {
  const a = nav?.querySelector("a.active");
  if (a && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2;
}

export default function VehicleDetail() {
  const { id, tab = "" } = useParams();
  const { capture } = useData();
  const { data: v, error, reload } = useLoad(() => api.get(`/vehicles/${id}`), [id]);
  const tabsRef = useRef(null);
  useEffect(() => keepActiveTabVisible(tabsRef.current), [tab, v]);
  if (!v) return <Loading error={error} />;
  const captureKind = { tanken: "fuel", kosten: "expense", fehler: "dtc" }[tab] ?? "service";
  return (
    <>
      <div className="tile dark" style={{ marginBottom: "var(--gap)", minHeight: 170, display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: "1rem", flexWrap: "wrap" }}>
        <VehicleArt body={v.body} icon={v.icon} className="vh-art" />
        <div style={{ position: "relative" }}>
          <div style={{ display: "flex", gap: "0.7rem", alignItems: "center", flexWrap: "wrap" }}><h1>{v.name}</h1><Plate plate={v.plate} /></div>
          <div className="sub" style={{ marginTop: 6 }}>{[[v.make, v.model, v.variant].filter(Boolean).join(" "), v.sold ? "verkauft" : null,
            v.access !== "owner" ? `geteilt von ${v.shared_by}${v.access === "view" ? ", nur ansehen" : ""}` : null].filter(Boolean).join(" · ")}</div>
          {v.odometer != null && <div className="odo" style={{ fontSize: "2.6rem", marginTop: 10 }}>{fmtKm(v.odometer)}<small>km</small></div>}
        </div>
        <div className="actions" style={{ marginTop: 0, position: "relative" }}>
          <Link className="btn" style={{ background: "var(--dark-2)", color: "var(--dark-ink)" }} to={`/vehicles/${v.id}/akte`}><Icon name="print" size={18} /> Akte</Link>
          {!v.sold && v.access !== "view" && <button className="btn primary" onClick={() => capture(captureKind, { vehicleId: v.id })}><Icon name="plus" size={18} /> Erfassen</button>}
        </div>
      </div>
      <nav className="tabs" aria-label="Bereiche" ref={tabsRef}>
        {TABS.map(([t, label]) => (
          <NavLink key={t} to={`/vehicles/${v.id}${t ? "/" + t : ""}`} end className={() => (tab === t ? "active" : "")}>{label}</NavLink>
        ))}
      </nav>
      {tab === "" && <PlanTab v={v} />}
      {tab === "tanken" && <FuelTab v={v} />}
      {tab === "kosten" && <CostTab v={v} />}
      {tab === "fahrten" && <Suspense fallback={<Loading />}><TripsTab v={v} /></Suspense>}
      {tab === "reifen" && <TireTab v={v} />}
      {tab === "fehler" && <DtcTab v={v} />}
      {tab === "obd" && <ObdTab v={v} onChange={reload} />}
      {tab === "daten" && <DataTab v={v} onSaved={reload} />}
    </>
  );
}

// ---------- Wartung ----------

function PlanTab({ v }) {
  const { capture, bump } = useData();
  const [params, setParams] = useSearchParams();
  const { data, error } = useLoad(() => Promise.all([api.get(`/vehicles/${v.id}/plan`), api.get(`/vehicles/${v.id}/services`)]), [v.id]);
  const [editing, setEditing] = useState(null);
  const [modelSheet, setModelSheet] = useState(false);
  useEffect(() => {
    const want = Number(params.get("item"));
    if (want && data) setEditing(data[0].items.find((i) => i.id === want) ?? null);
  }, [params, data]);
  if (!data) return <Loading error={error} />;
  const [plan, services] = data;
  const open = plan.items.filter((it) => it.status === "unknown" || it.status === "nointerval");
  const closeEditor = () => { setEditing(null); if (params.get("item")) setParams({}, { replace: true }); };
  const addDefaults = async () => {
    const r = await api.post(`/vehicles/${v.id}/plan/defaults`);
    toast(r.added ? `${r.added} Punkte ergänzt` : "Alle Standardpunkte sind schon da");
    bump();
  };
  return (
    <>
      <div className="section-head">
        <h2>Wartungsplan</h2>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn small" onClick={() => setModelSheet(true)}><Icon name="book" size={16} /> Intervalle fürs Modell</button>
          <button className="btn small" onClick={() => setEditing({})}>Punkt hinzufügen</button>
          <button className="btn small ghost" onClick={addDefaults}>Standardpunkte ergänzen</button>
        </div>
      </div>
      <p className="muted small" style={{ margin: "0 0.2rem 0.8rem" }}>
        {v.profile?.model ? "Intervalle aus der Modelldatenbank. " : "Intervalle sind allgemeine Richtwerte. Mit „Intervalle fürs Modell“ passen sie zu Motor und Getriebe. "}
        Maßgeblich ist der Serviceplan des Herstellers; jeder Wert lässt sich ändern.
      </p>
      {plan.items.length === 0 ? <div className="empty"><h3>Der Plan ist leer</h3><p>Übernimm die Standardpunkte oder leg eigene an.</p></div> : (
        <ul className="due-list">
          {plan.items.filter((it) => it.status !== "unknown" && it.status !== "nointerval").map((it) => {
            const t = dueText(it);
            return (
              <li key={it.id}>
                <button className="due-row plan-row" onClick={() => setEditing(it)}>
                  <span className="title">{it.title}{it.kind === "deadline" && <span className="muted small"> · Frist</span>}</span>
                  <span className="when"><strong>{t.main}</strong></span>
                  <span className="meta">
                    <Status status={it.status} />
                    {t.sub && <span className="tab">{t.sub}</span>}
                    <span>{intervalText(it)}</span>
                    {it.last_date && <span>zuletzt {fmtDate(it.last_date)}{it.last_km != null ? ` bei ${fmtKm(it.last_km)} km` : ""}</span>}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {open.length > 0 && (
        <div className="section">
          <h3 style={{ marginBottom: "0.3rem" }}>Noch ohne Startpunkt</h3>
          <p className="muted small">Trag ein, wann das zuletzt gemacht wurde (oder das Intervall aus dem Serviceplan). Vorher kann CarHelper nichts berechnen.</p>
          <ul className="rows">
            {open.map((it) => (
              <li key={it.id}>
                <button className="row" style={{ gridTemplateColumns: "1fr auto" }} onClick={() => setEditing(it)}>
                  <span className="main-col">
                    <span className="title" style={{ fontWeight: 500 }}>{it.title}</span>{it.kind === "deadline" && <span className="muted small"> · Frist</span>}
                    <span className="sub" style={{ display: "block" }}>{intervalText(it)}</span>
                  </span>
                  <span className="link small">{it.status === "nointerval" ? "Intervall eintragen" : "Eintragen"}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
      {plan.inactive.length > 0 && <p className="muted small" style={{ marginTop: "0.8rem" }}>Ausgeblendet: {plan.inactive.map((i) => (
        <button key={i.id} className="link" style={{ marginRight: "0.6rem" }} onClick={() => setEditing(i)}>{i.title}</button>))}</p>}

      <div className="section">
        <div className="section-head"><h2>Werkstatt und Wartung</h2></div>
        {services.length === 0 ? <p className="muted">Noch keine Einträge. Mit „Erfassen“ hakst du Planpunkte ab.</p> : (
          <ul className="rows">
            {services.map((s) => (
              <li key={s.id}>
                <button className="row" onClick={() => capture("service", { vehicleId: v.id, entry: s })}>
                  <span className="type-dot"><Icon name="wrench" size={18} /></span>
                  <span className="main-col">
                    <span className="title">{s.title}</span>
                    <span className="sub" style={{ display: "block" }}>
                      {[fmtDate(s.date), s.odometer != null ? `${fmtKm(s.odometer)} km` : null, s.workshop].filter(Boolean).join(" · ")}
                    </span>
                    {s.items.length > 0 && <span className="sub" style={{ display: "block" }}>{s.items.map((i) => i.title).join(", ")}</span>}
                  </span>
                  <span className="right">
                    {s.cost != null && <span className="amount">{fmtEur(s.cost)}</span>}
                    {s.document_url && safeUrl(s.document_url) && <><br /><a href={safeUrl(s.document_url)} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>Beleg</a></>}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {editing && <ItemEditor v={v} item={editing} onClose={closeEditor} />}
      {modelSheet && <ModelPlanSheet v={v} onClose={() => setModelSheet(false)} />}
    </>
  );
}

function ItemEditor({ v, item, onClose }) {
  const { bump, capture } = useData();
  const isNew = !item.id;
  const [f, set] = useForm({
    title: item.title ?? "", kind: item.kind ?? "service", interval_km: item.interval_km ?? "", interval_months: item.interval_months ?? "",
    base_date: item.base_date ?? "", base_km: item.base_km ?? "", due_date: item.due_date_fixed ?? "", active: item.active ?? true,
  });
  const save = async (e) => {
    e.preventDefault();
    const body = { title: f.title.trim(), kind: f.kind, interval_km: numOrNull(f.interval_km), interval_months: numOrNull(f.interval_months),
      base_date: f.base_date || null, base_km: numOrNull(f.base_km), due_date: f.due_date || null, hint: item.hint ?? null, active: f.active };
    try {
      if (isNew) await api.post(`/vehicles/${v.id}/items`, body); else await api.put(`/items/${item.id}`, body);
      toast(isNew ? "Punkt angelegt" : "Punkt gespeichert");
      bump();
      onClose();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    if (!window.confirm(`„${item.title}“ aus dem Plan löschen? Erledigte Einträge bleiben im Verlauf.`)) return;
    await api.del(`/items/${item.id}`);
    toast("Punkt gelöscht");
    bump();
    onClose();
  };
  return (
    <Sheet title={isNew ? "Planpunkt hinzufügen" : item.title} onClose={onClose}>
      {item.hint && <p className="muted">{item.hint}</p>}
      <form onSubmit={save} className="grid-2">
        <Field label="Bezeichnung" className="span-all"><input required value={f.title} onChange={set("title")} /></Field>
        <div className="span-all">
          <Segmented label="Art" value={f.kind} onChange={set("kind")} options={[["service", "Wartung"], ["deadline", "Frist"]]} />
        </div>
        <Field label="Alle … km"><UnitInput unit="km" inputMode="numeric" value={f.interval_km} onChange={set("interval_km")} /></Field>
        <Field label="Alle … Monate"><UnitInput unit="Mon." inputMode="numeric" value={f.interval_months} onChange={set("interval_months")} /></Field>
        <p className="span-all muted small" style={{ margin: 0 }}>Was zuerst erreicht wird, zählt.</p>
        <Field label="Zuletzt erledigt am" hint={item.history ? "Werkstatt-Einträge haben Vorrang" : "falls kein Eintrag existiert"}>
          <input type="date" value={f.base_date} onChange={set("base_date")} />
        </Field>
        <Field label="bei Kilometerstand"><UnitInput unit="km" inputMode="numeric" value={f.base_km} onChange={set("base_km")} /></Field>
        <Field label="Feste Fälligkeit" hint="z. B. HU laut Plakette; gilt, bis ein neuer Eintrag sie ablöst" className="span-all">
          <input type="date" value={f.due_date} onChange={set("due_date")} />
        </Field>
        {!isNew && <label className="check span-all"><input type="checkbox" checked={f.active} onChange={set("active")} /> Im Plan anzeigen</label>}
        <div className="span-all actions">
          <button className="btn primary">Speichern</button>
          {!isNew && <button type="button" className="btn" onClick={() => { onClose(); capture("service", { vehicleId: v.id, preset: { item_ids: [item.id] } }); }}>Als erledigt erfassen</button>}
          <span className="spacer" />
          {!isNew && <button type="button" className="btn ghost danger" onClick={remove}>Löschen</button>}
        </div>
      </form>
    </Sheet>
  );
}

// ---------- Tanken ----------

function FuelTab({ v }) {
  const { capture } = useData();
  const { data, error } = useLoad(() => api.get(`/vehicles/${v.id}/fuel`), [v.id]);
  if (!data) return <Loading error={error} />;
  const unit = v.fuel === "elektro" ? "kWh" : "l";
  const s = data.summary;
  const pts = [...data.entries].reverse().filter((e) => e.l_per_100 != null)
    .map((e) => ({ x: fmtDateShort(e.date), label: fmtDate(e.date), y: e.l_per_100, sub: `${fmtKm(e.distance)} km` }));
  const total = data.entries.reduce((a, e) => a + (e.total_cost || 0), 0);
  return (
    <>
      <div className="stat-strip">
        <div><span className="label">Zuletzt</span><span className="value">{s.last != null ? `${fmtNum(s.last)} ${unit}/100 km` : "–"}</span></div>
        <div><span className="label">Durchschnitt</span><span className="value">{s.avg != null ? `${fmtNum(s.avg)} ${unit}/100 km` : "–"}</span></div>
        <div><span className="label">Tankungen</span><span className="value">{data.entries.length}</span></div>
        <div><span className="label">Summe</span><span className="value">{fmtEur(total, 0)}</span></div>
      </div>
      {pts.length >= 2 && (
        <div className="panel" style={{ marginBottom: "1.4rem" }}>
          <h3 style={{ marginBottom: "0.6rem" }}>Verbrauch je Abschnitt</h3>
          <LineChart points={pts} unit={`${unit}/100 km`} format={(x) => fmtNum(x)} label="Verbrauch von voll zu voll" />
        </div>
      )}
      <p className="muted small">Verbrauch wird von voll zu voll gerechnet. Ist eine Tankung als „davor nicht erfasst“ markiert, zählt der Abschnitt nicht.</p>
      {data.entries.length === 0 ? <div className="empty"><h3>Noch nicht getankt</h3><button className="btn primary" onClick={() => capture("fuel", { vehicleId: v.id })}>Tankung erfassen</button></div> : (
        <div className="table-wrap">
          <table className="data">
            <thead><tr><th>Datum</th><th className="r">km-Stand</th><th className="r">Menge</th><th className="r">Betrag</th><th className="r">je {unit}</th><th className="r">Verbrauch</th><th /></tr></thead>
            <tbody>
              {data.entries.map((e) => (
                <tr key={e.id}>
                  <td>{fmtDate(e.date)}{!e.full && <span className="muted small"> · Teil</span>}{e.missed && <span className="muted small"> · Lücke</span>}</td>
                  <td className="r">{fmtKm(e.odometer)}</td>
                  <td className="r">{fmtNum(e.liters, 2)} {unit}</td>
                  <td className="r">{fmtEur(e.total_cost)}</td>
                  <td className="r">{e.price_per_l != null ? fmtNum(e.price_per_l, 3) : "–"}</td>
                  <td className="r">{e.l_per_100 != null ? fmtNum(e.l_per_100) : "–"}</td>
                  <td className="r"><button className="link" onClick={() => capture("fuel", { vehicleId: v.id, entry: e })}>Bearbeiten</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

// ---------- Kosten ----------

function CostTab({ v }) {
  const { capture } = useData();
  const { data, error } = useLoad(() => Promise.all([api.get(`/stats/${v.id}`), api.get(`/vehicles/${v.id}/expenses`)]), [v.id]);
  if (!data) return <Loading error={error} />;
  const [st, expenses] = data;
  const c = st.costs;
  const cats = Object.entries(c.by_category_12);
  const max = Math.max(...cats.map(([, x]) => x), 1);
  return (
    <>
      <div className="stat-strip">
        <div><span className="label">Letzte 12 Monate</span><span className="value">{fmtEur(c.last_12_months, 0)}</span></div>
        <div><span className="label">Im Monat</span><span className="value">{fmtEur(c.per_month, 0)}</span></div>
        <div><span className="label">Je Kilometer</span><span className="value">{c.per_km != null ? fmtEur(c.per_km) : "–"}</span></div>
        <div><span className="label">Dieses Jahr</span><span className="value">{fmtEur(c.this_year, 0)}</span></div>
      </div>
      {cats.length > 0 && (
        <div className="panel" style={{ marginBottom: "1.6rem" }}>
          <h3 style={{ marginBottom: "0.8rem" }}>Wofür, letzte 12 Monate</h3>
          <table className="data">
            <tbody>
              {cats.map(([k, x]) => (
                <tr key={k}>
                  <td style={{ width: "40%" }}>{st.category_labels[k] ?? k}</td>
                  <td><span style={{ display: "block", height: 10, width: `${(x / max) * 100}%`, minWidth: 4, background: "var(--series-1)", borderRadius: "0 4px 4px 0" }} /></td>
                  <td className="r" style={{ width: "7rem" }}>{fmtEur(x, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {c.per_km == null && <p className="muted small" style={{ marginTop: "0.6rem" }}>Die Kosten je Kilometer erscheinen, sobald CarHelper genug Kilometerstände aus dem letzten Jahr kennt.</p>}
        </div>
      )}
      <RecurringSection v={v} />
      <div className="section-head" style={{ marginTop: "2rem" }}><h2>Sonstige Kosten</h2><button className="btn small" onClick={() => capture("expense", { vehicleId: v.id })}>Kosten erfassen</button></div>
      <p className="muted small">Tanken und Werkstatt zählen automatisch mit. Hier stehen Versicherung, Steuer, Parken und alles andere.</p>
      {expenses.length === 0 ? <p className="muted">Noch nichts erfasst.</p> : (
        <ul className="rows">
          {expenses.map((e) => (
            <li key={e.id}>
              <button className="row" onClick={() => capture("expense", { vehicleId: v.id, entry: e })}>
                <span className="type-dot"><Icon name="euro" size={18} /></span>
                <span className="main-col"><span className="title">{EXPENSE_CATEGORIES[e.category] ?? e.category}</span>
                  <span className="sub" style={{ display: "block" }}>{[fmtDate(e.date), e.note].filter(Boolean).join(" · ")}</span></span>
                <span className="right amount">{fmtEur(e.amount)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// ---------- Reifen ----------

const SEASONS = [["sommer", "Sommer"], ["winter", "Winter"], ["ganzjahr", "Ganzjahr"]];

function TireTab({ v }) {
  const { bump } = useData();
  const { data, error } = useLoad(() => api.get(`/vehicles/${v.id}/tires`), [v.id]);
  const [edit, setEdit] = useState(null);
  const [action, setAction] = useState(null);
  if (!data) return <Loading error={error} />;
  const active = data.filter((t) => !t.retired);
  return (
    <>
      <div className="section-head"><h2>Reifensätze</h2><button className="btn small" onClick={() => setEdit({})}>Satz anlegen</button></div>
      <p className="muted small">Montierst du einen Satz, kommt der bisherige automatisch herunter. Kilometer zählen je Satz aus den Montagezeiten.</p>
      {active.length === 0 ? <div className="empty"><h3>Noch keine Reifen</h3><p>Leg Sommer- und Wintersatz an, dann zählt CarHelper die Kilometer je Satz und erinnert an Profil und Alter.</p></div> : (
        <ul className="rows">
          {active.map((t) => (
            <li key={t.id} className="row tire-row">
              <span className="type-dot"><Icon name="tire" size={18} /></span>
              <span className="main-col">
                <span className="title">{t.name}</span> {t.mounted && <span className="badge">montiert</span>}
                <span className="sub" style={{ display: "block" }}>
                  {[SEASONS.find((s) => s[0] === t.season)?.[1], [t.brand, t.model].filter(Boolean).join(" "), t.size, t.km != null ? `${fmtKm(t.km)} km` : null,
                    t.tread_mm != null ? `${fmtNum(t.tread_mm)} mm Profil` : null, t.age_years != null ? `${fmtNum(t.age_years)} Jahre alt` : null].filter(Boolean).join(" · ")}
                </span>
                {t.notes.map((n) => <span key={n} className="sub" style={{ display: "block" }}><Status status={t.status} label={n} /></span>)}
              </span>
              <span className="right tire-actions">
                <button className="btn small" onClick={() => setAction({ type: t.mounted ? "unmount" : "mount", tire: t })}>{t.mounted ? "Abmontieren" : "Montieren"}</button>
                <button className="btn small" onClick={() => setAction({ type: "tread", tire: t })}>Profil messen</button>
                <button className="btn small ghost" onClick={() => setEdit(t)}>Bearbeiten</button>
              </span>
            </li>
          ))}
        </ul>
      )}
      {data.length > active.length && <p className="muted small" style={{ marginTop: "0.8rem" }}>Ausgemustert: {data.filter((t) => t.retired).map((t) => (
        <button key={t.id} className="link" style={{ marginRight: "0.6rem" }} onClick={() => setEdit(t)}>{t.name}</button>))}</p>}
      {edit && <TireEditor v={v} tire={edit} onClose={() => setEdit(null)} />}
      {action && <TireAction v={v} {...action} onClose={() => setAction(null)} onDone={() => { setAction(null); bump(); }} />}
    </>
  );
}

function TireEditor({ v, tire, onClose }) {
  const { bump } = useData();
  const isNew = !tire.id;
  const [f, set] = useForm({
    name: tire.name ?? "", season: tire.season ?? "sommer", brand: tire.brand ?? "", model: tire.model ?? "", size: tire.size ?? "",
    dot: tire.dot ?? "", on_rims: tire.on_rims ?? false, storage: tire.storage ?? "", retired: tire.retired ?? false, note: tire.note ?? "",
  });
  const save = async (e) => {
    e.preventDefault();
    const body = { name: f.name.trim(), season: f.season, brand: strOrNull(f.brand), model: strOrNull(f.model), size: strOrNull(f.size),
      dot: strOrNull(f.dot), on_rims: f.on_rims, storage: strOrNull(f.storage), retired: f.retired, note: strOrNull(f.note) };
    try {
      if (isNew) await api.post(`/vehicles/${v.id}/tires`, body); else await api.put(`/tires/${tire.id}`, body);
      toast(isNew ? "Reifensatz angelegt" : "Reifensatz gespeichert");
      bump();
      onClose();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    if (!window.confirm(`„${tire.name}“ mit allen Montagezeiten löschen?`)) return;
    await api.del(`/tires/${tire.id}`);
    bump();
    onClose();
  };
  return (
    <Sheet title={isNew ? "Reifensatz anlegen" : tire.name} onClose={onClose}>
      <form onSubmit={save} className="grid-2">
        <Field label="Name"><input required value={f.name} onChange={set("name")} placeholder="Winterräder" /></Field>
        <div className="field"><span style={{ fontSize: "0.9rem", fontWeight: 500 }}>Saison</span><Segmented label="Saison" value={f.season} onChange={set("season")} options={SEASONS} /></div>
        <Field label="Marke"><input value={f.brand} onChange={set("brand")} /></Field>
        <Field label="Modell"><input value={f.model} onChange={set("model")} /></Field>
        <Field label="Größe"><input value={f.size} onChange={set("size")} placeholder="225/50 R17" /></Field>
        <Field label="DOT" hint="die vier Ziffern: Woche und Jahr, z. B. 2321"><input inputMode="numeric" maxLength={4} value={f.dot} onChange={set("dot")} /></Field>
        <Field label="Lagerort"><input value={f.storage} onChange={set("storage")} /></Field>
        <div style={{ display: "grid", gap: "0.4rem", alignContent: "end" }}>
          <label className="check"><input type="checkbox" checked={f.on_rims} onChange={set("on_rims")} /> Auf eigenen Felgen</label>
          {!isNew && <label className="check"><input type="checkbox" checked={f.retired} onChange={set("retired")} /> Ausgemustert</label>}
        </div>
        <div className="span-all actions">
          <button className="btn primary">Speichern</button><button type="button" className="btn ghost" onClick={onClose}>Abbrechen</button>
          <span className="spacer" />{!isNew && <button type="button" className="btn ghost danger" onClick={remove}>Löschen</button>}
        </div>
      </form>
    </Sheet>
  );
}

function TireAction({ v, type, tire, onClose, onDone }) {
  const [f, set] = useForm({ date: today(), km: v.odometer ?? "", mm: "" });
  const titles = { mount: `${tire.name} montieren`, unmount: `${tire.name} abmontieren`, tread: `Profil messen: ${tire.name}` };
  const save = async (e) => {
    e.preventDefault();
    try {
      if (type === "tread") await api.post(`/tires/${tire.id}/treads`, { date: f.date, mm: numOrNull(f.mm) });
      else await api.post(`/tires/${tire.id}/${type}`, { date: f.date, km: numOrNull(f.km) });
      toast({ mount: "Montiert", unmount: "Abmontiert", tread: "Profil gespeichert" }[type]);
      onDone();
    } catch (err) { toast(err.message, { error: true }); }
  };
  return (
    <Sheet title={titles[type]} onClose={onClose}>
      <form onSubmit={save} className="grid-2">
        <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
        {type === "tread"
          ? <Field label="Geringste Profiltiefe" hint="an der Stelle mit dem wenigsten Profil messen"><UnitInput unit="mm" inputMode="decimal" required value={f.mm} onChange={set("mm")} /></Field>
          : <Field label="Kilometerstand"><UnitInput unit="km" inputMode="numeric" value={f.km} onChange={set("km")} /></Field>}
        <div className="span-all actions"><button className="btn primary">Speichern</button><button type="button" className="btn ghost" onClick={onClose}>Abbrechen</button></div>
      </form>
    </Sheet>
  );
}

// ---------- Fehlercodes ----------

const DTC_STATUS = { open: ["due", "Offen"], fixed: ["ok", "Behoben"], ignored: ["unknown", "Ignoriert"] };

function DtcTab({ v }) {
  const { capture } = useData();
  const { data, error } = useLoad(() => api.get(`/vehicles/${v.id}/dtcs`), [v.id]);
  if (!data) return <Loading error={error} />;
  return (
    <>
      <div className="section-head"><h2>Fehlercodes</h2>
        <div className="actions" style={{ marginTop: 0 }}>
          <DiagnosisImport v={v} />
          <button className="btn small ghost" onClick={() => capture("dtc", { vehicleId: v.id })}>Code erfassen</button>
        </div>
      </div>
      <p className="muted small">Teil den Diagnosebericht in der Carly-App und füg den Link ein, oder lad die gespeicherte Seite (.mht), ein PDF oder Bildschirmfotos hoch. CarHelper liest Codes, Steuergerät, Bewertung, Kilometerstand und Datum. Allgemeine OBD-Codes (P0…, P2…, U0…) werden gedeutet, Herstellercodes bleiben, wie sie sind.</p>
      {data.length === 0 ? <p className="muted">Keine Fehlercodes erfasst.</p> : (
        <ul className="rows">
          {data.map((d) => (
            <li key={d.id}>
              <button className="row" onClick={() => capture("dtc", { vehicleId: v.id, entry: d })}>
                <span className="type-dot"><Icon name="alert" size={18} /></span>
                <span className="main-col">
                  <span className="title num">{d.code}</span> <span>{d.description}</span>
                  <span className="sub" style={{ display: "block" }}>
                    {[fmtDate(d.date), d.module, d.info?.area, { carly: "Carly", obd: "OBD", paperless: "Paperless" }[d.source] ?? null].filter(Boolean).join(" · ")}
                  </span>
                  {d.note && <span className="sub" style={{ display: "block" }}>{d.note}</span>}
                </span>
                <span className="right"><Status status={DTC_STATUS[d.status][0]} label={DTC_STATUS[d.status][1]} /></span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// ---------- OBD ----------

const LIVE = [
  ["battery_v", "Bordspannung", "V", 2], ["coolant_c", "Kühlmittel", "°C", 0], ["speed_kmh", "Tempo", "km/h", 0],
  ["rpm", "Drehzahl", "1/min", 0], ["fuel_pct", "Tank", "%", 0], ["ambient_c", "Außen", "°C", 0], ["odometer_km", "Kilometerstand", "km", 0],
];

function ObdTab({ v, onChange }) {
  const { data, error, reload } = useLoad(() => Promise.all([api.get(`/vehicles/${v.id}/obd`), api.get(`/vehicles/${v.id}/trips`)]), [v.id]);
  const [token, setToken] = useState(null);
  if (!data) return <Loading error={error} />;
  const [o, trips] = data;
  const live = o.obd.latest || {};
  const newToken = async () => {
    if (o.obd.configured && !window.confirm("Neuen Schlüssel erzeugen? Der alte funktioniert dann nicht mehr.")) return;
    const r = await api.post(`/vehicles/${v.id}/obd/token`);
    setToken(r.token);
    reload();
    onChange();
  };
  const revoke = async () => {
    if (!window.confirm("Schlüssel löschen? Der Adapter kann dann keine Daten mehr senden.")) return;
    await api.del(`/vehicles/${v.id}/obd/token`);
    setToken(null);
    reload();
    onChange();
  };
  const purpose = async (t, p) => {
    await api.put(`/trips/${t.id}`, { purpose: p || null, note: t.note });
    reload();
  };
  const bat = o.battery_24h.map((b) => ({ x: new Date(b.ts).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }), label: fmtDateTime(b.ts), y: b.v }));
  return (
    <>
      {o.obd.configured && (
        <>
          <div className="section-head"><h2>Live</h2><span className="muted small">{o.obd.last_seen ? `Letzter Messpunkt ${fmtDateTime(o.obd.last_seen)}` : "Noch keine Daten angekommen"}</span></div>
          <div className="stat-strip">
            {LIVE.filter(([k]) => live[k] != null).map(([k, label, unit, d]) => (
              <div key={k}><span className="label">{label}</span><span className="value">{k === "odometer_km" ? fmtKm(live[k]) : fmtNum(live[k], d)} <small className="muted">{unit}</small></span></div>
            ))}
            {o.obd.battery && o.obd.battery !== "ok" && <div><span className="label">Batterie</span><Status status={o.obd.battery} label={o.obd.battery === "due" ? "fast leer" : "schwach"} /></div>}
          </div>
          {bat.length >= 3 && (
            <div className="panel" style={{ marginBottom: "1.6rem" }}>
              <h3 style={{ marginBottom: "0.6rem" }}>Bordspannung, letzte 24 Stunden</h3>
              <LineChart points={bat} unit="V" format={(x) => fmtNum(x, 1)} label="Bordspannung der letzten 24 Stunden" />
            </div>
          )}
          <div className="section-head"><h2>Fahrten</h2></div>
          {trips.length === 0 ? <p className="muted">Fahrten erscheinen, sobald der Adapter bei laufendem Motor sendet.</p> : (
            <div className="table-wrap">
              <table className="data">
                <thead><tr><th>Start</th><th className="r">Dauer</th><th className="r">Strecke</th><th className="r">Ø</th><th>Zweck</th></tr></thead>
                <tbody>
                  {trips.map((t) => (
                    <tr key={t.id}>
                      <td>{fmtDateTime(t.start)}{t.running && <span className="badge" style={{ marginLeft: 6 }}>läuft</span>}</td>
                      <td className="r">{Math.floor(t.duration_s / 3600)}:{String(Math.round((t.duration_s % 3600) / 60)).padStart(2, "0")} h</td>
                      <td className="r">{fmtNum(t.distance_km)} km</td>
                      <td className="r">{t.avg_speed != null ? `${fmtNum(t.avg_speed, 0)} km/h` : "–"}</td>
                      <td>
                        <select aria-label="Zweck" value={t.purpose ?? ""} onChange={(e) => purpose(t, e.target.value)} style={{ minHeight: 34, padding: "0.2rem 0.4rem" }}>
                          <option value="">–</option><option value="privat">privat</option><option value="beruflich">beruflich</option><option value="arbeitsweg">Arbeitsweg</option>
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {v.access !== "owner" ? (
        <p className="muted small section">Adapter und Home Assistant verbindet {v.shared_by}, der das Fahrzeug angelegt hat. Die Werte siehst du hier trotzdem.</p>
      ) : <>
      <div className={o.obd.configured ? "section" : ""}><HaMapping v={v} onChange={onChange} /></div>

      <div className="section">
        <h2 style={{ marginBottom: "0.6rem" }}>Adapter direkt verbinden</h2>
        <div className="panel">
          <p>CarHelper nimmt Messpunkte von offenen OBD-Adaptern an. Getestet ist das Format des <strong>WiCAN Pro</strong> (HTTPS-Ziel mit AutoPID); eigene Skripte oder Home-Assistant-Automationen können dasselbe JSON schicken.</p>
          <p className="muted small">Der Carly-Adapter ist an die Carly-App gebunden und kann hier nicht senden. Fehlercodes daraus trägst du unter „Fehlercodes“ ein.</p>
          {token && (
            <div className="alert info" style={{ display: "block" }}>
              <strong>Dein Schlüssel – nur jetzt sichtbar</strong>
              <code style={{ display: "block", wordBreak: "break-all", margin: "0.4rem 0", fontSize: "0.95rem" }}>{token}</code>
              <button className="btn small" onClick={() => navigator.clipboard?.writeText(token).then(() => toast("Kopiert"))}>Kopieren</button>
            </div>
          )}
          <dl className="kv" style={{ margin: "1rem 0" }}>
            <dt>Adresse</dt><dd><code>{o.server_hint}</code></dd>
            <dt>Anmeldung</dt><dd>Bearer-Token {o.obd.configured ? `(endet auf …${o.obd.token_hint})` : "(noch keiner)"}</dd>
            <dt>Format</dt><dd><code>{"{\"autopid_data\": {…}}"}</code> oder <code>{"{\"ts\": …, \"values\": {…}}"}</code></dd>
          </dl>
          <details className="more">
            <summary>So richtest du den WiCAN Pro ein</summary>
            <ol style={{ margin: 0, paddingLeft: "1.2rem" }}>
              <li>Unter „Settings“ den CAN-Modus auf AutoPID stellen und das Fahrzeugprofil wählen.</li>
              <li>Im Reiter „Automate“ Grouping einschalten.</li>
              <li>Ein Ziel vom Typ HTTPS anlegen: die Adresse oben, Authentifizierung „Bearer Token“ mit deinem Schlüssel.</li>
              <li>Cycle auf 5000 bis 10000 ms stellen. Nach dem ersten Zyklus erscheinen hier die Werte.</li>
            </ol>
            <p className="muted small" style={{ marginTop: "0.6rem" }}>Die Namen der Werte (SPEED, ENGINE_RPM, BATTERY_VOLTAGE …) erkennt CarHelper in den üblichen Schreibweisen. Einzelne Messpunkte bleiben 90 Tage, Fahrten dauerhaft.</p>
          </details>
          <div className="actions">
            <button className="btn primary" onClick={newToken}>{o.obd.configured ? "Neuen Schlüssel erzeugen" : "Schlüssel erzeugen"}</button>
            {o.obd.configured && <button className="btn ghost danger" onClick={revoke}>Verbindung trennen</button>}
          </div>
        </div>
      </div>
      </>}
    </>
  );
}

// ---------- Daten ----------

function DataTab({ v, onSaved }) {
  const navigate = useNavigate();
  const { bump } = useData();
  const [f, set, setF] = useForm(vehicleState(v));
  const save = async (e) => {
    e.preventDefault();
    try {
      await api.put(`/vehicles/${v.id}`, vehicleBody(f));
      toast("Fahrzeugdaten gespeichert");
      onSaved();
      bump();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    const answer = window.prompt(`Zum Löschen tippe den Namen „${v.name}“. Alle Einträge gehen verloren. Zum Verkaufen trägst du besser das Verkaufsdatum ein.`);
    if (answer !== v.name) return;
    await api.del(`/vehicles/${v.id}`);
    toast(`${v.name} gelöscht`);
    bump();
    navigate("/vehicles");
  };
  return (
    <>
      <form onSubmit={save} className="panel" style={{ maxWidth: 760 }}>
        {v.access !== "view" && (
          <div className="actions" style={{ marginTop: 0, marginBottom: "1rem" }}>
            <ScanButton onResult={(data) => setF((old) => applyScan(old, data, true))} />
            <span className="muted small">füllt nur leere Felder</span>
          </div>
        )}
        <fieldset disabled={v.access === "view"} style={{ border: 0, padding: 0, margin: 0 }}>
          <VehicleFields f={f} set={set} full />
        </fieldset>
        {v.access !== "view" && (
          <div className="actions">
            <button className="btn primary">Speichern</button>
            <span className="spacer" />
            {v.access === "owner" && <button type="button" className="btn ghost danger" onClick={remove}>Fahrzeug löschen</button>}
          </div>
        )}
      </form>
      <SharePanel v={v} />
    </>
  );
}
