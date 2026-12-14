import { useEffect, useMemo, useState } from "react";
import { api, download } from "../api.js";
import { Loading, toast, useData, useLoad } from "../components/feedback.jsx";
import { Field, Icon, Segmented, Sheet, UnitInput, numOrNull, strOrNull, useForm } from "../components/ui.jsx";
import { fmtKm, fmtNum, today } from "../format.js";
import HeatMap from "../components/HeatMap.jsx";
import CalendarHeat from "../components/CalendarHeat.jsx";

const PURPOSE = { beruflich: "Beruflich", arbeitsweg: "Arbeitsweg", privat: "Privat" };
const SHORT = { beruflich: "B", arbeitsweg: "A", privat: "P" };
const MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];

const hm = (s) => s.slice(11, 16);
const dayKey = (s) => s.slice(0, 10);
const dayLabel = (k) => new Date(k + "T12:00:00").toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
const route = (t) => [t.start_place || "Start unbekannt", t.end_place || "Ziel unbekannt"];

export default function TripsTab({ v }) {
  return (
    <>
      <MapSection v={v} />
      <ActivitySection v={v} />
      <Logbook v={v} />
    </>
  );
}

// ---------- Karte ----------

function MapSection({ v }) {
  const [days, setDays] = useState("365");
  const { data } = useLoad(() => api.get(`/vehicles/${v.id}/heatmap?days=${days}`), [v.id, days]);
  const empty = data && data.points.length === 0;
  return (
    <div className="section" style={{ marginTop: 0 }}>
      <div className="section-head">
        <h2>Wo du fährst</h2>
        <Segmented label="Zeitraum" value={days} onChange={setDays} options={[["30", "30 Tage"], ["365", "1 Jahr"], ["0", "Alles"]]} />
      </div>
      <div className="tile map-tile">
        <HeatMap points={data?.points ?? []} bounds={data?.bounds} label={`Heatmap der gefahrenen Strecken, ${data?.trips ?? 0} Fahrten`} />
        {empty && (
          <div className="map-empty">
            <strong>Noch keine Strecken</strong>
            <span>Die Karte füllt sich, sobald Fahrten mit Standort ankommen: vom OBD-Adapter mit GPS oder aus Home Assistant (Standort der Handy-App oder des Autos).</span>
          </div>
        )}
      </div>
      {data && !empty && <p className="muted small" style={{ margin: "0.5rem 0.2rem 0" }}>{data.trips} Fahrten mit Standort. Je kräftiger, desto öfter warst du dort unterwegs.</p>}
    </div>
  );
}

function ActivitySection({ v }) {
  const { data } = useLoad(() => api.get(`/vehicles/${v.id}/activity`), [v.id]);
  return (
    <div className="section">
      <div className="section-head"><h2>Wann du fährst</h2></div>
      <div className="tile">{data ? <CalendarHeat data={data} /> : <p className="muted">Lade …</p>}</div>
    </div>
  );
}

// ---------- Fahrtenbuch ----------

function Logbook({ v }) {
  const { bump } = useData();
  const now = new Date();
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);
  const { data, error, reload } = useLoad(() => api.get(`/vehicles/${v.id}/logbook?year=${year}${month ? `&month=${month}` : ""}`), [v.id, year, month]);
  const [editing, setEditing] = useState(null);
  const [adding, setAdding] = useState(false);
  const [places, setPlaces] = useState(false);

  const groups = useMemo(() => {
    const g = [];
    for (const t of data?.trips ?? []) {
      const k = dayKey(t.start);
      if (!g.length || g[g.length - 1][0] !== k) g.push([k, []]);
      g[g.length - 1][1].push(t);
    }
    return g;
  }, [data]);

  const setPurpose = async (t, purpose) => {
    try {
      await api.patch(`/trips/${t.id}`, { purpose });
      reload();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const bulk = async (ids, purpose, text) => {
    const r = await api.post(`/vehicles/${v.id}/trips/purpose`, { ids, purpose });
    toast(`${r.changed} Fahrten ${text}`);
    reload();
  };
  const exportCsv = () => download(`/vehicles/${v.id}/logbook.csv?year=${year}`, `Fahrtenbuch-${year}.csv`).catch((e) => toast(e.message, { error: true }));

  const years = Array.from(new Set([now.getFullYear(), ...(data?.years ?? [])])).sort((a, b) => b - a);
  const open = (data?.trips ?? []).filter((t) => !t.purpose && !t.running);
  const suggested = open.filter((t) => t.suggested_purpose);
  const tot = data?.totals;
  const sum = tot ? Object.values(tot).reduce((a, b) => a + b, 0) : 0;

  return (
    <div className="section">
      <div className="section-head">
        <h2>Fahrtenbuch</h2>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn small" onClick={() => setAdding(true)}><Icon name="plus" size={16} /> Fahrt eintragen</button>
          <button className="btn small ghost" onClick={() => setPlaces(true)}>Orte</button>
          <button className="btn small ghost" onClick={exportCsv}>Export {year}</button>
        </div>
      </div>
      <div className="logbook-filter">
        <select aria-label="Jahr" value={year} onChange={(e) => setYear(Number(e.target.value))}>{years.map((y) => <option key={y} value={y}>{y}</option>)}</select>
        <select aria-label="Monat" value={month} onChange={(e) => setMonth(Number(e.target.value))}>
          <option value={0}>Ganzes Jahr</option>
          {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
        </select>
      </div>
      {!data ? <Loading error={error} /> : (
        <>
          {sum > 0 && (
            <div className="purpose-totals" aria-label="Kilometer nach Zweck">
              {[...Object.keys(PURPOSE), "offen"].map((k) => tot[k] > 0 && (
                <div key={k} className={`pt pt-${k}`}>
                  <span className="label">{PURPOSE[k] ?? "Noch offen"}</span>
                  <strong className="num">{fmtKm(tot[k])} km</strong>
                  <span className="muted small num">{fmtNum((tot[k] / sum) * 100, 0)} %</span>
                </div>
              ))}
            </div>
          )}
          {(suggested.length > 0 || open.length > 0) && (
            <div className="logbook-hint">
              <span>{open.length} {open.length === 1 ? "Fahrt ist" : "Fahrten sind"} noch ohne Zweck.</span>
              {suggested.length > 0 && <button className="btn small" onClick={() => Promise.all(suggested.map((t) => api.patch(`/trips/${t.id}`, { purpose: t.suggested_purpose }))).then(() => { toast(`${suggested.length} Vorschläge übernommen`); reload(); })}>
                {suggested.length} Vorschläge aus deinen Orten übernehmen</button>}
              <button className="btn small ghost" onClick={() => bulk(open.map((t) => t.id), "privat", "als privat markiert")}>Alle offenen privat</button>
            </div>
          )}
          {groups.length === 0 ? (
            <div className="empty"><h3>Keine Fahrten {month ? `im ${MONTHS[month - 1]}` : `in ${year}`}</h3>
              <p>Mit OBD-Adapter oder Home Assistant entstehen Fahrten von selbst. Sonst trägst du sie hier ein.</p></div>
          ) : groups.map(([k, trips]) => (
            <div key={k} className="trip-day">
              <h3 className="day-head">{dayLabel(k)} <span className="muted small num">{fmtNum(trips.reduce((a, t) => a + t.distance_km, 0), 0)} km</span></h3>
              <ul className="rows">
                {trips.map((t) => {
                  const [a, b] = route(t);
                  return (
                    <li key={t.id} className="trip-row">
                      <button className="trip-main" onClick={() => setEditing(t)}>
                        <span className="num trip-time">{hm(t.start)}–{t.running ? "läuft" : hm(t.end)}</span>
                        <span className="trip-route"><span className="from">{a}</span> <span className="to"><span aria-hidden="true">→</span><span className="sr-only">nach</span> {b}</span></span>
                        <span className="muted small num trip-km">
                          {fmtNum(t.distance_km, 1)} km{t.start_km != null && <> · <span className="nowrap">{fmtKm(t.start_km)}–{fmtKm(t.end_km)}</span></>}
                          {t.note ? ` · ${t.note}` : ""}{t.changes.length ? " · geändert" : ""}
                        </span>
                      </button>
                      <div className="purpose-pick" role="group" aria-label="Zweck">
                        {Object.entries(PURPOSE).map(([p, l]) => (
                          <button key={p} type="button" aria-pressed={t.purpose === p} title={l}
                            className={t.purpose === p ? `on pt-${p}` : t.suggested_purpose === p ? "suggest" : ""}
                            onClick={() => setPurpose(t, t.purpose === p ? null : p)}>
                            <span aria-hidden="true">{SHORT[p]}</span><span className="sr-only">{l}</span>
                          </button>
                        ))}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
          <p className="muted small" style={{ marginTop: "0.8rem" }}>
            Änderungen an Fahrten, die älter als {data.lock_days} Tage sind, und an automatisch erfassten Kilometerständen werden
            protokolliert und im Export ausgewiesen. Ob das Fahrtenbuch steuerlich anerkannt wird, entscheidet das Finanzamt.
            Eine zertifizierte Lösung ist CarHelper nicht.
          </p>
        </>
      )}
      {editing && <TripSheet t={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); bump(); }} />}
      {adding && <NewTripSheet v={v} onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload(); }} />}
      {places && <PlacesSheet geocode={data?.geocode} onClose={() => { setPlaces(false); reload(); }} />}
    </div>
  );
}

function TripSheet({ t, onClose, onSaved }) {
  const [f, set] = useForm({
    purpose: t.purpose ?? t.suggested_purpose ?? "", note: t.note ?? "", partner: t.partner ?? "", driver: t.driver ?? "",
    start_place: t.start_address ?? "", end_place: t.end_address ?? "", start_km: t.start_km ?? "", end_km: t.end_km ?? "",
  });
  const [track, setTrack] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saveAs, setSaveAs] = useState(null);
  useEffect(() => {
    if (t.has_track || t.source === "obd") api.get(`/trips/${t.id}/track`).then((r) => setTrack(r.track)).catch(() => {});
  }, [t.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.patch(`/trips/${t.id}`, {
        purpose: f.purpose || null, note: strOrNull(f.note), partner: strOrNull(f.partner), driver: strOrNull(f.driver),
        start_place: strOrNull(f.start_place), end_place: strOrNull(f.end_place),
        start_km: numOrNull(f.start_km), end_km: numOrNull(f.end_km),
      });
      toast("Fahrt gespeichert");
      onSaved();
    } catch (err) { toast(err.message, { error: true }); } finally { setBusy(false); }
  };
  const merge = async () => {
    try { await api.post(`/trips/${t.id}/merge-next`); toast("Mit der nächsten Fahrt zusammengelegt"); onSaved(); }
    catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    if (!window.confirm("Fahrt löschen?")) return;
    await api.del(`/trips/${t.id}`);
    toast("Fahrt gelöscht");
    onSaved();
  };
  const [a, b] = route(t);
  return (
    <Sheet title={`${a} → ${b}`} onClose={onClose}>
      <p className="muted small" style={{ marginTop: 0 }}>
        {new Date(t.start).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}, {hm(t.start)}–{hm(t.end)} · {fmtNum(t.distance_km, 1)} km
        {t.max_speed ? ` · höchstens ${t.max_speed} km/h` : ""} · {t.source === "manual" ? "von Hand eingetragen" : "automatisch erfasst"}
      </p>
      {track?.length > 1 && <div className="tile map-tile" style={{ padding: 0, marginBottom: "1rem" }}><HeatMap track={track} height={220} label="Strecke der Fahrt" /></div>}
      <form onSubmit={save}>
        <div className="field span-all" style={{ marginBottom: "0.8rem" }}>
          <Segmented label="Zweck" value={f.purpose} onChange={set("purpose")} options={[["beruflich", "Beruflich"], ["arbeitsweg", "Arbeitsweg"], ["privat", "Privat"]]} />
          {!t.purpose && t.suggested_purpose && <span className="muted small" style={{ marginLeft: "0.6rem" }}>Vorschlag aus deinen Orten</span>}
        </div>
        <div className="grid-2">
          <Field label="Reisezweck" className="span-all"><input value={f.note} onChange={set("note")} placeholder="z. B. Kundentermin, Baustelle" /></Field>
          <Field label="Besuchte Firma oder Person"><input value={f.partner} onChange={set("partner")} /></Field>
          <Field label="Fahrer"><input value={f.driver} onChange={set("driver")} /></Field>
          <Field label="Start (Adresse)" hint={t.start_place && t.start_place !== t.start_address ? `Ort: ${t.start_place}` : null}><input value={f.start_place} onChange={set("start_place")} /></Field>
          <Field label="Ziel (Adresse)" hint={t.end_place && t.end_place !== t.end_address ? `Ort: ${t.end_place}` : null}><input value={f.end_place} onChange={set("end_place")} /></Field>
          <Field label="km-Stand Beginn"><UnitInput unit="km" inputMode="numeric" value={f.start_km} onChange={set("start_km")} /></Field>
          <Field label="km-Stand Ende"><UnitInput unit="km" inputMode="numeric" value={f.end_km} onChange={set("end_km")} /></Field>
        </div>
        {(t.start_point || t.end_point) && (
          <p className="small" style={{ marginTop: "0.8rem" }}>
            Als eigenen Ort merken:{" "}
            {t.start_point && <button type="button" className="link" onClick={() => setSaveAs({ point: t.start_point, address: t.start_address })}>Start</button>}
            {t.start_point && t.end_point && " · "}
            {t.end_point && <button type="button" className="link" onClick={() => setSaveAs({ point: t.end_point, address: t.end_address })}>Ziel</button>}
          </p>
        )}
        {t.changes.length > 0 && (
          <details className="more" style={{ marginTop: "0.8rem" }}>
            <summary>{t.changes.length} nachträgliche {t.changes.length === 1 ? "Änderung" : "Änderungen"}</summary>
            <ul className="change-list">
              {t.changes.map((c, i) => <li key={i} className="small"><span className="muted num">{new Date(c.ts).toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" })}</span> {c.field}: {c.old ?? "–"} → {c.new ?? "–"}</li>)}
            </ul>
          </details>
        )}
        <div className="actions">
          <button className="btn primary" disabled={busy}>{busy ? "Speichere …" : "Speichern"}</button>
          <button type="button" className="btn" onClick={merge}>Mit nächster Fahrt zusammenlegen</button>
          <span className="spacer" />
          <button type="button" className="btn ghost" onClick={remove}>Löschen</button>
        </div>
      </form>
      {saveAs && <PlaceEditor place={{ name: "", lat: saveAs.point[0], lon: saveAs.point[1], address: saveAs.address, radius_m: 150, purpose: "" }}
        onClose={() => setSaveAs(null)} onSaved={() => { setSaveAs(null); onSaved(); }} />}
    </Sheet>
  );
}

function NewTripSheet({ v, onClose, onSaved }) {
  const [f, set] = useForm({ date: today(), start_time: "08:00", end_time: "09:00", start_km: v.odometer ?? "", end_km: "",
    start_place: "", end_place: "", purpose: "beruflich", note: "", partner: "", driver: "" });
  const [busy, setBusy] = useState(false);
  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.post(`/vehicles/${v.id}/trips`, {
        date: f.date, start_time: f.start_time, end_time: f.end_time, start_km: numOrNull(f.start_km), end_km: numOrNull(f.end_km),
        start_place: strOrNull(f.start_place), end_place: strOrNull(f.end_place), purpose: f.purpose || null,
        note: strOrNull(f.note), partner: strOrNull(f.partner), driver: strOrNull(f.driver),
      });
      toast("Fahrt eingetragen");
      onSaved();
    } catch (err) { toast(err.message, { error: true }); } finally { setBusy(false); }
  };
  return (
    <Sheet title="Fahrt eintragen" onClose={onClose}>
      <form onSubmit={save}>
        <div className="grid-2">
          <Field label="Datum" className="span-all"><input type="date" required value={f.date} onChange={set("date")} /></Field>
          <Field label="Beginn"><input type="time" required value={f.start_time} onChange={set("start_time")} /></Field>
          <Field label="Ende"><input type="time" required value={f.end_time} onChange={set("end_time")} /></Field>
          <Field label="km-Stand Beginn"><UnitInput unit="km" inputMode="numeric" required value={f.start_km} onChange={set("start_km")} /></Field>
          <Field label="km-Stand Ende"><UnitInput unit="km" inputMode="numeric" required value={f.end_km} onChange={set("end_km")} /></Field>
          <Field label="Start"><input value={f.start_place} onChange={set("start_place")} placeholder="Adresse oder Ort" /></Field>
          <Field label="Ziel"><input value={f.end_place} onChange={set("end_place")} placeholder="Adresse oder Ort" /></Field>
          <div className="field span-all">
            <Segmented label="Zweck" value={f.purpose} onChange={set("purpose")} options={[["beruflich", "Beruflich"], ["arbeitsweg", "Arbeitsweg"], ["privat", "Privat"]]} />
          </div>
          <Field label="Reisezweck" className="span-all"><input value={f.note} onChange={set("note")} /></Field>
          <Field label="Besuchte Firma oder Person"><input value={f.partner} onChange={set("partner")} /></Field>
          <Field label="Fahrer"><input value={f.driver} onChange={set("driver")} /></Field>
        </div>
        <div className="actions">
          <button className="btn primary" disabled={busy}>{busy ? "Speichere …" : "Eintragen"}</button>
          <button type="button" className="btn ghost" onClick={onClose}>Abbrechen</button>
        </div>
      </form>
    </Sheet>
  );
}

// ---------- Orte ----------

function PlacesSheet({ geocode, onClose }) {
  const { data, reload } = useLoad(() => api.get("/places"), []);
  const [editing, setEditing] = useState(null);
  const [geo, setGeo] = useState(!!geocode);
  const toggleGeo = async (on) => {
    setGeo(on);
    try { await api.put("/logbook/geocode", { on }); toast(on ? "Adressen werden ermittelt" : "Keine Adressen mehr von OpenStreetMap"); }
    catch (err) { setGeo(!on); toast(err.message, { error: true }); }
  };
  const here = () => {
    if (!navigator.geolocation) return toast("Standort ist in diesem Browser nicht verfügbar", { error: true });
    navigator.geolocation.getCurrentPosition(
      (p) => setEditing({ name: "", lat: p.coords.latitude, lon: p.coords.longitude, radius_m: 150, purpose: "", address: "" }),
      () => toast("Standort nicht freigegeben", { error: true }), { enableHighAccuracy: true, timeout: 10000 });
  };
  return (
    <Sheet title="Orte" onClose={onClose}>
      <p className="muted small" style={{ marginTop: 0 }}>
        Fahrten, die an einem deiner Orte beginnen oder enden, tragen dessen Namen. Hat der Ort einen Zweck (z. B. Büro: Arbeitsweg),
        schlägt CarHelper ihn für die Fahrt vor.
      </p>
      {!data ? <p className="muted">Lade …</p> : data.length === 0 ? <p className="muted">Noch keine Orte. Öffne eine Fahrt und tipp auf „Start“ oder „Ziel merken“, oder leg hier deinen aktuellen Standort an.</p> : (
        <ul className="rows">
          {data.map((p) => (
            <li key={p.id}>
              <button className="row" style={{ gridTemplateColumns: "1fr auto" }} onClick={() => setEditing(p)}>
                <span className="main-col"><span className="title">{p.name}</span>
                  <span className="sub" style={{ display: "block" }}>{[p.address, `Umkreis ${p.radius_m} m`, PURPOSE[p.purpose]].filter(Boolean).join(" · ")}</span></span>
                <span className="link small">Ändern</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="actions"><button className="btn" onClick={here}>Aktuellen Standort als Ort anlegen</button></div>
      <label className="check" style={{ marginTop: "1.2rem" }}>
        <input type="checkbox" checked={geo} onChange={(e) => toggleGeo(e.target.checked)} />
        Adressen für Start und Ziel über OpenStreetMap ermitteln
      </label>
      <p className="muted small">Dafür schickt dein Server die Koordinaten von Start und Ziel an den Adressdienst Nominatim von OpenStreetMap. Eigene Orte bleiben auf deinem Server.</p>
      {editing && <PlaceEditor place={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </Sheet>
  );
}

function PlaceEditor({ place, onClose, onSaved }) {
  const [f, set] = useForm({ name: place.name ?? "", address: place.address ?? "", radius_m: String(place.radius_m ?? 150), purpose: place.purpose ?? "" });
  const save = async (e) => {
    e.preventDefault();
    const body = { name: f.name.trim(), address: strOrNull(f.address), lat: place.lat, lon: place.lon, radius_m: numOrNull(f.radius_m) ?? 150, purpose: f.purpose || null };
    try {
      if (place.id) await api.put(`/places/${place.id}`, body);
      else await api.post("/places", body);
      toast(`${body.name} gespeichert`);
      onSaved();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => { await api.del(`/places/${place.id}`); toast("Ort gelöscht"); onSaved(); };
  return (
    <Sheet title={place.id ? place.name : "Ort merken"} onClose={onClose} labelledBy="place-title">
      <form onSubmit={save}>
        <div className="grid-2">
          <Field label="Name" hint="z. B. Zuhause, Büro, Kunde Meier"><input required value={f.name} onChange={set("name")} /></Field>
          <Field label="Umkreis"><UnitInput unit="m" inputMode="numeric" value={f.radius_m} onChange={set("radius_m")} /></Field>
          <Field label="Adresse" className="span-all"><input value={f.address} onChange={set("address")} /></Field>
          <div className="field span-all">
            <Segmented label="Zweck für Fahrten hierher" value={f.purpose} onChange={set("purpose")} options={[["", "Keiner"], ["beruflich", "Beruflich"], ["arbeitsweg", "Arbeitsweg"], ["privat", "Privat"]]} />
          </div>
        </div>
        <p className="muted small num">{place.lat.toFixed(5)}, {place.lon.toFixed(5)}</p>
        <div className="actions">
          <button className="btn primary">Speichern</button>
          <button type="button" className="btn ghost" onClick={onClose}>Abbrechen</button>
          {place.id && <><span className="spacer" /><button type="button" className="btn ghost" onClick={remove}>Löschen</button></>}
        </div>
      </form>
    </Sheet>
  );
}
