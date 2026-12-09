import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { toast, useData } from "./feedback.jsx";
import { Field, Sheet } from "./ui.jsx";
import { intervalText } from "../format.js";

let modelsCache = null;
export function useModels() {
  const [list, setList] = useState(modelsCache);
  useEffect(() => {
    if (modelsCache) return;
    api.get("/models").then((r) => { modelsCache = r.models; setList(r.models); }).catch(() => setList([]));
  }, []);
  return list;
}

const detailCache = {};
function useModelDetail(id) {
  const [d, setD] = useState(id ? detailCache[id] ?? null : null);
  useEffect(() => {
    if (!id) { setD(null); return; }
    if (detailCache[id]) { setD(detailCache[id]); return; }
    let alive = true;
    api.get(`/models/${id}`).then((r) => { detailCache[id] = r; if (alive) setD(r); }).catch(() => {});
    return () => { alive = false; };
  }, [id]);
  return d;
}

const norm = (s) => (s || "").toLowerCase().replace(/[^a-z0-9äöü]/g, "");

export function timingText(e) {
  if (!e) return "";
  if (e.timing === "chain") return "Steuerkette, kein Riemenwechsel";
  if (e.timing === "gear") return "Zahnräder, kein Riemenwechsel";
  if (e.timing === "unknown") return "Steuertrieb im Serviceheft prüfen";
  if (!e.belt_km && !e.belt_months) return "Zahnriemen, Intervall laut Serviceheft";
  return `Zahnriemen ${intervalText({ interval_km: e.belt_km, interval_months: e.belt_months })}`;
}

/** Modell aus der Datenbank wählen: Suche, dann Motor, Getriebe, Serviceart und Allrad. */
export function ModelPicker({ value, onChange, year, hints = {} }) {
  const models = useModels();
  const [q, setQ] = useState("");
  const [searching, setSearching] = useState(!value?.model);
  const detail = useModelDetail(value?.model);
  useEffect(() => { if (value?.model) setSearching(false); }, [value?.model]);

  const hits = useMemo(() => {
    if (!models) return [];
    const words = q.toLowerCase().split(/\s+/).map(norm).filter(Boolean);
    const scored = models.map((m) => {
      const hay = norm([m.make, m.name, ...m.aliases].join(" "));
      if (!words.length) return [0, m];
      if (!words.every((w) => hay.includes(w))) return null;
      const yearOk = year && m.years[0] <= year && year <= m.years[1];
      return [words.join("").length + (yearOk ? 5 : 0), m];
    }).filter(Boolean);
    return scored.sort((a, b) => b[0] - a[0]).slice(0, words.length ? 8 : 0).map(([, m]) => m);
  }, [models, q, year]);

  const set = (patch) => onChange({ ...value, ...patch });
  // Nach der Modellwahl Motor und Getriebe aus den Fahrzeugdaten vorbelegen
  useEffect(() => {
    if (!detail || !value?.model || detail.id !== value.model || value.gearbox) return;
    const code = (hints.engine_code || "").toUpperCase().replace(/\s/g, "");
    let engine = value.engine;
    if (!engine && code) {
      let best = 0;
      for (const e of detail.engines) for (const c of e.codes) if (code.startsWith(c.toUpperCase()) && c.length > best) { best = c.length; engine = e.id; }
    }
    if (!engine && hints.fuel) {
      const same = detail.engines.filter((e) => e.fuel === hints.fuel);
      if (same.length === 1) engine = same[0].id;
    }
    const autos = detail.gearboxes.filter((g) => g.transmission === "automatik");
    const gearbox = hints.transmission === "automatik" && autos.length ? autos[0].id : "manual";
    onChange({ ...value, engine: engine ?? null, gearbox });
  }, [detail?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const pick = (m) => {
    onChange({ model: m.id, engine: null, gearbox: null, regime: null, awd: false });
    setSearching(false);
    setQ("");
  };

  if (searching || !value?.model) {
    return (
      <div className="model-search">
        <Field label="Modell suchen" hint="z. B. „T6“, „Sharan“, „Nugget“, „Ducato“">
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Marke oder Modell" autoComplete="off" />
        </Field>
        {models == null ? <p className="muted small">Lade Modelle …</p> : (
          <ul className="model-hits" role="listbox" aria-label="Gefundene Modelle">
            {hits.map((m) => (
              <li key={m.id}>
                <button type="button" className="model-hit" onClick={() => pick(m)}>
                  <span><strong>{m.make}</strong> {m.name}</span>
                  <span className="muted small num">{m.years[0]}–{m.years[1] >= 2026 ? "heute" : m.years[1]}</span>
                </button>
              </li>
            ))}
            {hits.length === 0 && q.trim() && <li className="muted small" style={{ padding: "0.4rem 0.2rem" }}>Nichts gefunden. Dann bleibt es beim allgemeinen Plan.</li>}
          </ul>
        )}
        {value?.model && <button type="button" className="link small" onClick={() => setSearching(false)}>Zurück</button>}
      </div>
    );
  }
  if (!detail) return <p className="muted small">Lade …</p>;
  const engine = detail.engines.find((e) => e.id === value.engine);
  return (
    <div className="model-picked">
      <div className="model-head">
        <div>
          <div className="model-name"><strong>{detail.make}</strong> {detail.name}</div>
          <div className="muted small num">{detail.years[0]}–{detail.years[1] >= 2026 ? "heute" : detail.years[1]}</div>
        </div>
        <button type="button" className="link small" onClick={() => setSearching(true)}>Anderes Modell</button>
      </div>
      <div className="grid-2">
        <Field label="Motor" className="span-all">
          <select value={value.engine ?? ""} onChange={(e) => set({ engine: e.target.value || null })}>
            <option value="">Bitte wählen</option>
            {detail.engines.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
        </Field>
        {engine && (
          <div className="engine-info span-all">
            <span className={`timing ${engine.timing}`}>{timingText(engine)}</span>
            {engine.codes.length > 0 && <span className="muted small"> · Motorkennbuchstaben {engine.codes.slice(0, 8).join(", ")}{engine.codes.length > 8 ? " …" : ""}</span>}
            {engine.note && <p className="small" style={{ margin: "0.35rem 0 0" }}>{engine.note}</p>}
          </div>
        )}
        <Field label="Getriebe">
          <select value={value.gearbox ?? "manual"} onChange={(e) => set({ gearbox: e.target.value })}>
            {detail.gearboxes.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
        </Field>
        {detail.regimes.length > 0 ? (
          <Field label="Serviceart" hint="steht im Serviceheft">
            <select value={value.regime ?? ""} onChange={(e) => set({ regime: e.target.value || null })}>
              <option value="">Passend zum Baujahr</option>
              {detail.regimes.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          </Field>
        ) : <p className="muted small" style={{ alignSelf: "end" }}>Für dieses Modell sind keine Serviceintervalle hinterlegt, nur Motor und Getriebe.</p>}
        {detail.awd && (
          <label className="check span-all">
            <input type="checkbox" checked={!!value.awd} onChange={(e) => set({ awd: e.target.checked })} /> Allradantrieb ({detail.awd})
          </label>
        )}
      </div>
    </div>
  );
}

/** Vorgeschlagener Plan zum Profil, als kompakte Liste. */
export function usePlanSuggestion(profile, year) {
  const [plan, setPlan] = useState(null);
  const key = JSON.stringify([profile, year]);
  useEffect(() => {
    if (!profile?.model) { setPlan(null); return; }
    let alive = true;
    const t = setTimeout(() => {
      api.post("/models/plan", { profile, year: year || null }).then((p) => alive && setPlan(p)).catch(() => alive && setPlan(null));
    }, 150);
    return () => { alive = false; clearTimeout(t); };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return plan;
}

export function PlanList({ plan }) {
  if (!plan) return null;
  const shown = plan.items.filter((i) => i.source);
  return (
    <div className="plan-preview">
      {shown.length > 0 && (
        <ul className="plan-lines">
          {shown.map((i) => (
            <li key={i.key}><span>{i.title}</span><span className="num">{intervalText(i)}</span></li>
          ))}
        </ul>
      )}
      {plan.notes.map((n) => <p key={n} className="small" style={{ margin: "0.4rem 0 0" }}>{n}</p>)}
      <p className="muted small" style={{ margin: "0.5rem 0 0" }}>Dazu kommen die üblichen Punkte (HU, Bremsen, Filter …). {plan.disclaimer}</p>
    </div>
  );
}

const ACTION = { add: "neu", update: "ändern", deactivate: "ausblenden", same: "passt" };

function iv(x) {
  return x ? intervalText(x) : "–";
}

/** Bestehenden Plan mit der Modelldatenbank abgleichen und Änderungen gezielt übernehmen. */
export function ModelPlanSheet({ v, onClose }) {
  const { bump } = useData();
  const [profile, setProfile] = useState(null);
  const [guessed, setGuessed] = useState(false);
  const [pre, setPre] = useState(null);
  const [picked, setPicked] = useState({});
  const [busy, setBusy] = useState(false);
  const year = v.year || (v.first_registration ? Number(v.first_registration.slice(0, 4)) : null);

  useEffect(() => {
    api.get(`/vehicles/${v.id}/profile`).then((r) => { setProfile(r.profile || { model: null }); setGuessed(r.guessed); }).catch(() => setProfile({ model: null }));
  }, [v.id]);

  const key = JSON.stringify(profile);
  useEffect(() => {
    if (!profile?.model) { setPre(null); return; }
    let alive = true;
    api.post(`/vehicles/${v.id}/profile/preview`, { profile, year }).then((r) => {
      if (!alive) return;
      setPre(r);
      setPicked(Object.fromEntries(r.rows.filter((x) => x.action !== "same").map((x) => [x.key, true])));
    }).catch((e) => alive && toast(e.message, { error: true }));
    return () => { alive = false; };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  const changes = pre ? pre.rows.filter((r) => r.action !== "same") : [];
  const same = pre ? pre.rows.filter((r) => r.action === "same").length : 0;
  const count = changes.filter((r) => picked[r.key]).length;
  const vc = pre?.vehicle_changes ?? {};
  const vcText = [vc.fuel && `Antrieb: ${vc.fuel}`, vc.transmission && `Getriebe: ${vc.transmission === "automatik" ? "Automatik" : "Schaltgetriebe"}`, vc.body && "Bauform: Camper"].filter(Boolean);

  const apply = async () => {
    setBusy(true);
    try {
      const keys = changes.filter((r) => picked[r.key]).map((r) => r.key);
      const r = await api.post(`/vehicles/${v.id}/profile/apply`, { profile, keys });
      toast(r.changed ? `${r.changed} Punkte angepasst` : "Modell gespeichert");
      bump();
      onClose();
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet title="Intervalle aus der Modelldatenbank" onClose={onClose}>
      {profile == null ? <p className="muted">Lade …</p> : (
        <>
          {guessed && profile.model && <p className="small" style={{ marginTop: 0 }}>Aus den Fahrzeugdaten erkannt. Prüf Motor und Getriebe.</p>}
          <ModelPicker value={profile} onChange={(p) => { setProfile(p); setGuessed(false); }} year={year}
            hints={{ engine_code: v.engine_code, fuel: v.fuel, transmission: v.transmission }} />
          {pre && (
            <div className="section" style={{ marginTop: "1.2rem" }}>
              <h3 style={{ marginBottom: "0.3rem" }}>{changes.length ? "Vorgeschlagene Änderungen" : "Dein Plan passt schon"}</h3>
              {!pre.plan.engine && <p className="small">Ohne Motor bleibt der Zahnriemen unverändert. Wähl den Motor, um ihn mit abzugleichen.</p>}
              {changes.length > 0 && (
                <ul className="diff-list">
                  {changes.map((r) => (
                    <li key={r.key}>
                      <label className="diff-row">
                        <input type="checkbox" checked={!!picked[r.key]} onChange={(e) => setPicked({ ...picked, [r.key]: e.target.checked })} />
                        <span className="diff-main">
                          <span className="diff-title">{r.title} <span className={`tag ${r.action}`}>{ACTION[r.action]}</span></span>
                          <span className="small num">
                            {r.action === "update" && <>{iv(r.current)} <span aria-hidden="true">→</span><span className="sr-only">wird zu</span> <strong>{iv(r.suggested)}</strong></>}
                            {r.action === "add" && <strong>{iv(r.suggested)}</strong>}
                            {r.action === "deactivate" && "bei diesem Motor nicht nötig"}
                          </span>
                          {r.hint && r.action !== "deactivate" && <span className="muted small diff-hint">{r.hint}</span>}
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              )}
              {same > 0 && <p className="muted small">{same} weitere Punkte stimmen schon.</p>}
              {pre.plan.notes.map((n) => <p key={n} className="small">{n}</p>)}
              {vcText.length > 0 && <p className="small">Außerdem wird gesetzt: {vcText.join(", ")}.</p>}
              <p className="muted small">Erledigt-Einträge, Startpunkte und feste Termine bleiben. {pre.plan.disclaimer}</p>
              <div className="actions">
                <button className="btn primary" disabled={busy} onClick={apply}>{busy ? "Übernehme …" : count ? `${count} ${count === 1 ? "Änderung" : "Änderungen"} übernehmen` : "Modell speichern"}</button>
                <button className="btn ghost" onClick={onClose}>Abbrechen</button>
              </div>
            </div>
          )}
        </>
      )}
    </Sheet>
  );
}

