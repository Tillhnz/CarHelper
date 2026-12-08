import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { EXPENSE_CATEGORIES } from "../components/forms.jsx";
import { Loading, toast, useData, useLoad } from "../components/feedback.jsx";
import { Field, Icon, Sheet, UnitInput, numOrNull, strOrNull, useForm } from "../components/ui.jsx";
import { fmtDate, fmtEur, today } from "../format.js";

// ---------- Home Assistant: Entitäten je Fahrzeug ----------

const DOMAIN_FOR = {
  odometer: ["sensor.", "input_number."], fuel: ["sensor.", "input_number."], battery: ["sensor.", "input_number."],
  speed: ["sensor."], running: ["binary_sensor.", "input_boolean.", "sensor."], location: ["device_tracker."],
};
const HINT = {
  odometer: "z. B. vom WiCAN (ODOMETER) oder FordPass",
  fuel: "für die Tankerkennung; Tankinhalt in den Fahrzeugdaten eintragen",
  battery: "für den Batteriewächter",
  running: "z. B. „Android Auto verbunden“ aus der HA-App: dann zählt CarHelper Fahrten",
  location: "für Fahrtstrecken und die Tankstelle beim Tanken",
  speed: "optional",
};

export function HaMapping({ v, onChange }) {
  const { bump } = useData();
  const { data, error } = useLoad(() => api.get("/integrations").then((i) => (i.ha.token_set ? api.get("/integrations/ha/entities") : null)), [v.id]);
  const [map, setMap] = useState(v.ha_entities || {});
  if (data === null && !error) {
    return (
      <div className="panel">
        <h2>Home Assistant</h2>
        <p className="muted" style={{ marginTop: "0.6rem" }}>Kennt Home Assistant das Auto schon (WiCAN, FordPass, Handy-App), kann CarHelper die Werte von dort lesen. <Link to="/settings">Home Assistant verbinden</Link></p>
      </div>
    );
  }
  if (!data) return <Loading error={error} />;
  const save = async (e) => {
    e.preventDefault();
    try {
      await api.put(`/vehicles/${v.id}/ha`, { entities: map });
      toast("Zuordnung gespeichert", { detail: "CarHelper fragt Home Assistant jetzt jede Minute ab." });
      onChange?.();
      bump();
    } catch (err) { toast(err.message, { error: true }); }
  };
  return (
    <form className="panel" onSubmit={save}>
      <h2>Home Assistant</h2>
      <p className="muted small" style={{ margin: "0.4rem 0 1rem" }}>Welche Entität liefert welchen Wert? Leer lassen, was es nicht gibt.</p>
      <div className="grid-2">
        {Object.entries(data.fields).map(([key, label]) => {
          const opts = data.entities.filter((e) => DOMAIN_FOR[key].some((d) => e.entity_id.startsWith(d)));
          return (
            <Field key={key} label={label} hint={HINT[key]}>
              <input list={`ha-${key}`} value={map[key] ?? ""} placeholder="Entität suchen"
                onChange={(e) => setMap({ ...map, [key]: e.target.value })} />
              <datalist id={`ha-${key}`}>
                {opts.map((e) => <option key={e.entity_id} value={e.entity_id}>{`${e.name} (${e.state}${e.unit ? " " + e.unit : ""})`}</option>)}
              </datalist>
            </Field>
          );
        })}
      </div>
      <div className="actions"><button className="btn primary">Zuordnung speichern</button></div>
    </form>
  );
}

// ---------- Wiederkehrende Kosten ----------

const INTERVALS = [[1, "monatlich"], [3, "vierteljährlich"], [6, "halbjährlich"], [12, "jährlich"]];
const intervalLabel = (m) => INTERVALS.find((x) => x[0] === m)?.[1] ?? `alle ${m} Monate`;

export function RecurringSection({ v }) {
  const { bump } = useData();
  const { data, error, reload } = useLoad(() => api.get(`/vehicles/${v.id}/recurring`), [v.id]);
  const [edit, setEdit] = useState(null);
  if (!data) return <Loading error={error} />;
  return (
    <div className="section">
      <div className="section-head"><h2>Wiederkehrend</h2><button className="btn small" onClick={() => setEdit({})}>Hinzufügen</button></div>
      <p className="muted small" style={{ margin: "0 0.2rem 0.8rem" }}>Versicherung, Steuer, Stellplatz: einmal anlegen, CarHelper bucht sie am Stichtag. Kommt später die Rechnung über Paperless, wird nur der Betrag angepasst.</p>
      {data.length === 0 ? <p className="muted" style={{ margin: "0 0.2rem" }}>Noch keine wiederkehrenden Kosten.</p> : (
        <ul className="rows">
          {data.map((r) => (
            <li key={r.id}>
              <button className="row" onClick={() => setEdit(r)}>
                <span className="type-dot"><Icon name="euro" size={18} /></span>
                <span className="main-col"><span className="title">{r.category_label}</span>
                  <span className="sub" style={{ display: "block" }}>{intervalLabel(r.interval_months)} · nächste Buchung {fmtDate(r.next_date)}{r.active ? "" : " · pausiert"}{r.note ? ` · ${r.note}` : ""}</span></span>
                <span className="right amount">{fmtEur(r.amount)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {edit && <RecurringEditor v={v} r={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); reload(); bump(); }} />}
    </div>
  );
}

function RecurringEditor({ v, r, onClose, onSaved }) {
  const isNew = !r.id;
  const [f, set] = useForm({
    category: r.category ?? "versicherung", amount: r.amount ?? "", interval_months: String(r.interval_months ?? 12),
    next_date: r.next_date ?? today(), note: r.note ?? "", active: r.active ?? true,
  });
  const save = async (e) => {
    e.preventDefault();
    const body = { category: f.category, amount: numOrNull(f.amount), interval_months: Number(f.interval_months), next_date: f.next_date, note: strOrNull(f.note), active: f.active };
    try {
      if (isNew) await api.post(`/vehicles/${v.id}/recurring`, body); else await api.put(`/recurring/${r.id}`, body);
      toast(isNew ? "Angelegt" : "Gespeichert", { detail: f.next_date <= today() ? "Fällige Buchungen wurden nachgetragen." : null });
      onSaved();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    if (!window.confirm("Wiederholung löschen? Bereits gebuchte Kosten bleiben.")) return;
    await api.del(`/recurring/${r.id}`);
    onSaved();
  };
  return (
    <Sheet title={isNew ? "Wiederkehrende Kosten" : EXPENSE_CATEGORIES[r.category]} onClose={onClose}>
      <form onSubmit={save} className="grid-2">
        <Field label="Art">
          <select value={f.category} onChange={set("category")}>{Object.entries(EXPENSE_CATEGORIES).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        </Field>
        <Field label="Betrag"><UnitInput unit="€" inputMode="decimal" required value={f.amount} onChange={set("amount")} /></Field>
        <Field label="Wie oft">
          <select value={f.interval_months} onChange={set("interval_months")}>{INTERVALS.map(([m, l]) => <option key={m} value={m}>{l}</option>)}</select>
        </Field>
        <Field label="Nächste Buchung" hint="liegt das Datum zurück, wird nachgebucht"><input type="date" required value={f.next_date} onChange={set("next_date")} /></Field>
        <Field label="Notiz" className="span-all"><input value={f.note} onChange={set("note")} placeholder="z. B. HUK, Vertragsnummer" /></Field>
        {!isNew && <label className="check span-all"><input type="checkbox" checked={f.active} onChange={set("active")} /> Aktiv</label>}
        <div className="span-all actions">
          <button className="btn primary">Speichern</button>
          <button type="button" className="btn ghost" onClick={onClose}>Abbrechen</button>
          <span className="spacer" />
          {!isNew && <button type="button" className="btn ghost danger" onClick={remove}>Löschen</button>}
        </div>
      </form>
    </Sheet>
  );
}
