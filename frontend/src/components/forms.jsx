import { useEffect, useState } from "react";
import { api } from "../api.js";
import { fmtKm, fmtNum, today } from "../format.js";
import { toast } from "./feedback.jsx";
import { Field, Segmented, Status, UnitInput, numOrNull, strOrNull, useForm } from "./ui.jsx";

export const EXPENSE_CATEGORIES = {
  versicherung: "Versicherung", steuer: "Kfz-Steuer", reparatur: "Reparatur", teile: "Teile und Zubehör",
  reifen: "Reifen", pflege: "Pflege und Wäsche", parken: "Parken", maut: "Maut und Vignette",
  pruefung: "Prüfungen (HU, Gas …)", camping: "Camping und Stellplatz", sonstiges: "Sonstiges",
};

function useSubmit(onDone) {
  const [busy, setBusy] = useState(false);
  const run = async (e, fn) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fn();
      onDone?.(res);
      return res;
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };
  return [busy, run];
}

function FormActions({ busy, label, onCancel, onDelete }) {
  return (
    <div className="actions">
      <button className="btn primary" disabled={busy}>{busy ? "Speichere …" : label}</button>
      {onCancel && <button type="button" className="btn ghost" onClick={onCancel}>Abbrechen</button>}
      <span className="spacer" />
      {onDelete && <button type="button" className="btn ghost danger" onClick={onDelete}>Löschen</button>}
    </div>
  );
}

const odoHint = (v) => (v?.odometer != null ? `Zuletzt ${fmtKm(v.odometer)} km` : null);

async function confirmDelete(path, what, onDone) {
  if (!window.confirm(`${what} wirklich löschen?`)) return;
  try {
    await api.del(path);
    toast(`${what} gelöscht`);
    onDone?.(null);
  } catch (err) {
    toast(err.message, { error: true });
  }
}

// ---------- Tanken ----------

export function FuelForm({ vehicle, entry, preset, onDone, onCancel }) {
  const p = preset ?? {};
  const [f, set] = useForm({
    date: entry?.date ?? p.date ?? today(), odometer: entry?.odometer ?? p.odometer ?? "", liters: entry?.liters ?? p.liters ?? "",
    total_cost: entry?.total_cost ?? p.total_cost ?? "", full: entry?.full ?? p.full ?? true, missed: entry?.missed ?? false,
    station: entry?.station ?? p.station ?? "", note: entry?.note ?? p.note ?? "",
  });
  const [busy, run] = useSubmit(onDone);
  const price = numOrNull(f.total_cost) && numOrNull(f.liters) ? numOrNull(f.total_cost) / numOrNull(f.liters) : null;
  const unit = vehicle?.fuel === "elektro" ? "kWh" : "l";
  const submit = (e) => run(e, async () => {
    const body = { date: f.date, odometer: numOrNull(f.odometer), liters: numOrNull(f.liters), total_cost: numOrNull(f.total_cost),
      full: f.full, missed: f.missed, station: strOrNull(f.station), note: strOrNull(f.note) };
    const r = entry ? await api.put(`/fuel/${entry.id}`, body) : await api.post(`/vehicles/${vehicle.id}/fuel`, body);
    if (r.warning) toast("Gespeichert, aber bitte prüfen", { detail: r.warning, error: true });
    else toast(entry ? "Tankung geändert" : "Tankung gespeichert",
      { detail: r.l_per_100 != null ? `${fmtNum(r.l_per_100)} ${unit}/100 km seit dem letzten Volltanken` : f.full ? "Der Verbrauch erscheint ab der zweiten vollen Tankung." : null });
    return r;
  });
  return (
    <form onSubmit={submit} className="grid-2">
      <Field label="Kilometerstand" hint={odoHint(vehicle)}>
        <UnitInput unit="km" inputMode="numeric" required value={f.odometer} onChange={set("odometer")} />
      </Field>
      <Field label="Menge"><UnitInput unit={unit} inputMode="decimal" required value={f.liters} onChange={set("liters")} /></Field>
      <Field label="Betrag" hint={price ? `${fmtNum(price, 3)} € je ${unit}` : null}>
        <UnitInput unit="€" inputMode="decimal" value={f.total_cost} onChange={set("total_cost")} />
      </Field>
      <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
      <div className="span-all" style={{ display: "grid", gap: "0.5rem" }}>
        <label className="check"><input type="checkbox" checked={f.full} onChange={set("full")} /> Vollgetankt</label>
        <label className="check"><input type="checkbox" checked={f.missed} onChange={set("missed")} /> Davor eine Tankung nicht erfasst</label>
      </div>
      <details className="more span-all">
        <summary>Tankstelle und Notiz</summary>
        <div className="grid-2">
          <Field label="Tankstelle"><input value={f.station} onChange={set("station")} /></Field>
          <Field label="Notiz"><input value={f.note} onChange={set("note")} /></Field>
        </div>
      </details>
      <div className="span-all">
        <FormActions busy={busy} label={entry ? "Änderung speichern" : "Tankung speichern"} onCancel={onCancel}
          onDelete={entry && (() => confirmDelete(`/fuel/${entry.id}`, "Tankung", onDone))} />
      </div>
    </form>
  );
}

// ---------- Werkstatt / Wartung ----------

export function ServiceForm({ vehicle, entry, preset, onDone, onCancel }) {
  const [items, setItems] = useState(null);
  const p = preset ?? {};
  const [f, set, setF] = useForm({
    date: entry?.date ?? p.date ?? today(), odometer: entry?.odometer ?? p.odometer ?? (vehicle?.odometer ?? ""), title: entry?.title ?? p.title ?? "",
    workshop: entry?.workshop ?? p.workshop ?? "", cost: entry?.cost ?? p.cost ?? "", note: entry?.note ?? "", document_url: entry?.document_url ?? p.document_url ?? "",
    item_ids: entry?.items?.map((i) => i.id) ?? p.item_ids ?? [],
  });
  const [busy, run] = useSubmit(onDone);
  useEffect(() => {
    api.get(`/vehicles/${vehicle.id}/plan`).then((pl) => {
      setItems(pl.items);
      // Aus einem Beleg erkannte Arbeiten (Schlüssel) auf die Planpunkte dieses Fahrzeugs abbilden
      if (p.item_keys?.length && !p.item_ids?.length) {
        const ids = pl.items.filter((i) => p.item_keys.includes(i.key)).map((i) => i.id);
        setF((old) => ({ ...old, item_ids: ids }));
      }
    }).catch(() => setItems([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [vehicle.id]);
  // Die Bezeichnung folgt den angehakten Punkten, bis man sie selbst ändert
  const [titleTouched, setTitleTouched] = useState(!!entry || !!preset?.title);
  const autoTitle = (ids) => (ids.length === 1 ? (items || []).find((i) => i.id === ids[0])?.title ?? "" : ids.length > 1 ? "Wartung" : "");
  useEffect(() => {
    if (!titleTouched && items) setF((old) => ({ ...old, title: autoTitle(old.item_ids) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items]);
  const toggle = (id) => setF((old) => {
    const ids = old.item_ids.includes(id) ? old.item_ids.filter((x) => x !== id) : [...old.item_ids, id];
    return { ...old, item_ids: ids, title: titleTouched ? old.title : autoTitle(ids) };
  });
  const submit = (e) => run(e, async () => {
    const body = { date: f.date, odometer: numOrNull(f.odometer), title: f.title.trim(), workshop: strOrNull(f.workshop),
      cost: numOrNull(f.cost), note: strOrNull(f.note), document_url: strOrNull(f.document_url), item_ids: f.item_ids };
    const r = entry ? await api.put(`/services/${entry.id}`, body) : await api.post(`/vehicles/${vehicle.id}/services`, body);
    if (r.warning) toast("Gespeichert, aber bitte prüfen", { detail: r.warning, error: true });
    else toast(entry ? "Eintrag geändert" : "Wartung gespeichert",
      { detail: f.item_ids.length ? `${f.item_ids.length} ${f.item_ids.length === 1 ? "Punkt" : "Punkte"} im Plan erledigt` : null });
    return r;
  });
  return (
    <form onSubmit={submit} className="grid-2">
      <div className="span-all">
        <div className="field" style={{ marginBottom: "0.3rem", fontWeight: 500, fontSize: "0.9rem" }}>Was wurde gemacht?</div>
        {items == null ? <p className="muted small">Lade Wartungsplan …</p> : items.length === 0 ? (
          <p className="muted small">Kein Wartungsplan. Beschreibe die Arbeit unten.</p>
        ) : (
          <div className="item-checks">
            {items.map((i) => (
              <label key={i.id}>
                <input type="checkbox" checked={f.item_ids.includes(i.id)} onChange={() => toggle(i.id)} />
                <span>{i.title}</span>
                {(i.status === "due" || i.status === "soon") && <Status status={i.status} />}
              </label>
            ))}
          </div>
        )}
      </div>
      <Field label="Bezeichnung" className="span-all"><input required value={f.title} onChange={(e) => { setTitleTouched(true); set("title")(e); }} placeholder="z. B. Inspektion" /></Field>
      <Field label="Kilometerstand" hint={odoHint(vehicle)}><UnitInput unit="km" inputMode="numeric" value={f.odometer} onChange={set("odometer")} /></Field>
      <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
      <Field label="Kosten"><UnitInput unit="€" inputMode="decimal" value={f.cost} onChange={set("cost")} /></Field>
      <Field label="Werkstatt"><input value={f.workshop} onChange={set("workshop")} placeholder="selbst gemacht" /></Field>
      <details className="more span-all" open={!!(entry?.note || entry?.document_url)}>
        <summary>Notiz und Beleg</summary>
        <div className="grid-2">
          <Field label="Notiz" className="span-all"><textarea value={f.note} onChange={set("note")} /></Field>
          <Field label="Link zum Beleg" hint="z. B. das Dokument in Paperless-ngx" className="span-all">
            <input type="url" value={f.document_url} onChange={set("document_url")} placeholder="https://" />
          </Field>
        </div>
      </details>
      <div className="span-all">
        <FormActions busy={busy} label={entry ? "Änderung speichern" : "Wartung speichern"} onCancel={onCancel}
          onDelete={entry && (() => confirmDelete(`/services/${entry.id}`, "Eintrag", onDone))} />
      </div>
    </form>
  );
}

// ---------- Kosten ----------

export function ExpenseForm({ vehicle, entry, preset, onDone, onCancel }) {
  const p = preset ?? {};
  const [f, set] = useForm({
    date: entry?.date ?? p.date ?? today(), category: entry?.category ?? p.category ?? "versicherung", amount: entry?.amount ?? p.amount ?? "",
    odometer: entry?.odometer ?? p.odometer ?? "", note: entry?.note ?? p.note ?? "", document_url: entry?.document_url ?? p.document_url ?? "",
  });
  const [busy, run] = useSubmit(onDone);
  const submit = (e) => run(e, async () => {
    const body = { date: f.date, category: f.category, amount: numOrNull(f.amount), odometer: numOrNull(f.odometer),
      note: strOrNull(f.note), document_url: strOrNull(f.document_url) };
    const r = entry ? await api.put(`/expenses/${entry.id}`, body) : await api.post(`/vehicles/${vehicle.id}/expenses`, body);
    toast(entry ? "Kosten geändert" : "Kosten gespeichert");
    return r;
  });
  return (
    <form onSubmit={submit} className="grid-2">
      <Field label="Art">
        <select value={f.category} onChange={set("category")}>
          {Object.entries(EXPENSE_CATEGORIES).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
      </Field>
      <Field label="Betrag"><UnitInput unit="€" inputMode="decimal" required value={f.amount} onChange={set("amount")} /></Field>
      <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
      <Field label="Kilometerstand" hint="optional"><UnitInput unit="km" inputMode="numeric" value={f.odometer} onChange={set("odometer")} /></Field>
      <Field label="Notiz" className="span-all"><input value={f.note} onChange={set("note")} /></Field>
      <Field label="Link zum Beleg" hint="optional, z. B. Paperless-ngx" className="span-all">
        <input type="url" value={f.document_url} onChange={set("document_url")} placeholder="https://" />
      </Field>
      <div className="span-all">
        <FormActions busy={busy} label={entry ? "Änderung speichern" : "Kosten speichern"} onCancel={onCancel}
          onDelete={entry && (() => confirmDelete(`/expenses/${entry.id}`, "Eintrag", onDone))} />
      </div>
    </form>
  );
}

// ---------- Kilometerstand ----------

export function ReadingForm({ vehicle, onDone, onCancel }) {
  const [f, set] = useForm({ date: today(), km: "", note: "" });
  const [busy, run] = useSubmit(onDone);
  const submit = (e) => run(e, async () => {
    const r = await api.post(`/vehicles/${vehicle.id}/readings`, { date: f.date, km: numOrNull(f.km), note: strOrNull(f.note) });
    if (r.warning) toast("Gespeichert, aber bitte prüfen", { detail: r.warning, error: true });
    else toast("Kilometerstand gespeichert");
    return r;
  });
  return (
    <form onSubmit={submit} className="grid-2">
      <p className="span-all muted small" style={{ margin: 0 }}>
        Tanken, Werkstatt und OBD halten den Stand ohnehin aktuell. Hier füllst du Lücken, damit die Prognosen stimmen.
      </p>
      <Field label="Kilometerstand" hint={odoHint(vehicle)}><UnitInput unit="km" inputMode="numeric" required value={f.km} onChange={set("km")} /></Field>
      <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
      <div className="span-all"><FormActions busy={busy} label="Stand speichern" onCancel={onCancel} /></div>
    </form>
  );
}

// ---------- Fehlercode ----------

export function DtcForm({ vehicle, entry, onDone, onCancel }) {
  const [f, set] = useForm({
    date: entry?.date ?? today(), code: entry?.code ?? "", description: entry?.description ?? "", module: entry?.module ?? "",
    status: entry?.status ?? "open", source: entry?.source ?? "carly", odometer: entry?.odometer ?? "", note: entry?.note ?? "",
  });
  const [info, setInfo] = useState(null);
  const [busy, run] = useSubmit(onDone);
  useEffect(() => {
    const c = f.code.trim();
    if (c.length < 5) return setInfo(null);
    const t = setTimeout(() => api.get(`/dtc/describe/${encodeURIComponent(c)}`).then(setInfo).catch(() => {}), 250);
    return () => clearTimeout(t);
  }, [f.code]);
  const submit = (e) => run(e, async () => {
    const body = { date: f.date, code: f.code.trim(), description: strOrNull(f.description) ?? info?.description ?? null,
      module: strOrNull(f.module), status: f.status, source: f.source, odometer: numOrNull(f.odometer), note: strOrNull(f.note) };
    const r = entry ? await api.put(`/dtcs/${entry.id}`, body) : await api.post(`/vehicles/${vehicle.id}/dtcs`, body);
    toast(entry ? "Fehlercode geändert" : "Fehlercode gespeichert");
    return r;
  });
  return (
    <form onSubmit={submit} className="grid-2">
      <Field label="Code" hint={info?.standard ? [info.area, info.generic ? "allgemeiner Code" : "Herstellercode"].join(", ") : "z. B. P0401 oder ein Herstellercode aus Carly"}>
        <input required value={f.code} onChange={set("code")} autoCapitalize="characters" spellCheck={false} />
      </Field>
      <Field label="Steuergerät" hint="optional, z. B. Motor"><input value={f.module} onChange={set("module")} /></Field>
      <Field label="Beschreibung" className="span-all" hint={!f.description && info?.description ? `Vorschlag: ${info.description}` : null}>
        <input value={f.description} onChange={set("description")} placeholder={info?.description || ""} />
      </Field>
      <Field label="Datum"><input type="date" required value={f.date} onChange={set("date")} /></Field>
      <Field label="Kilometerstand"><UnitInput unit="km" inputMode="numeric" value={f.odometer} onChange={set("odometer")} /></Field>
      <div className="span-all" style={{ display: "flex", gap: "1rem", flexWrap: "wrap" }}>
        <Segmented label="Stand" value={f.status} onChange={set("status")}
          options={[["open", "Offen"], ["fixed", "Behoben"], ["ignored", "Ignoriert"]]} />
        <Segmented label="Quelle" value={f.source} onChange={set("source")}
          options={[["carly", "Carly"], ["obd", "OBD"], ["manual", "Sonstige"]]} />
      </div>
      <Field label="Notiz" className="span-all"><textarea value={f.note} onChange={set("note")} placeholder="Symptome, was die Werkstatt sagt …" /></Field>
      <div className="span-all">
        <FormActions busy={busy} label={entry ? "Änderung speichern" : "Fehlercode speichern"} onCancel={onCancel}
          onDelete={entry && (() => confirmDelete(`/dtcs/${entry.id}`, "Fehlercode", onDone))} />
      </div>
    </form>
  );
}
