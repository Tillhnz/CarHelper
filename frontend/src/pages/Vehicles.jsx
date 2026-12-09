import { Link, useNavigate } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { Loading, toast, useData, useLoad } from "../components/feedback.jsx";
import { Field, IconPicker, Plate, Segmented, Status, UnitInput, VehicleArt, numOrNull, strOrNull, useForm } from "../components/ui.jsx";
import { dueText, fmtKm } from "../format.js";
import ScanButton, { applyScan } from "../components/Scan.jsx";
import { ModelPicker, PlanList, usePlanSuggestion } from "../components/ModelPicker.jsx";

export const BODIES = { kleinwagen: "Kleinwagen", limousine: "Limousine", kombi: "Kombi", suv: "SUV", van: "Van", transporter: "Transporter", camper: "Camper", sonstiges: "Sonstiges" };
export const FUELS = { benzin: "Benzin", diesel: "Diesel", hybrid: "Hybrid", elektro: "Elektro", lpg: "Autogas", cng: "Erdgas" };

export default function Vehicles() {
  const { data, error } = useLoad(() => api.get("/vehicles"));
  const [showSold, setShowSold] = useState(false);
  if (!data) return <Loading error={error} />;
  const active = data.filter((v) => !v.sold);
  const sold = data.filter((v) => v.sold);
  return (
    <>
      <div className="page-head">
        <h1>Fahrzeuge</h1>
        <Link className="btn primary" to="/vehicles/new">Fahrzeug anlegen</Link>
      </div>
      <div className="vehicle-grid">
        {active.map((v) => <VehicleTile key={v.id} v={v} />)}
        <Link className="tile vehicle-tile add" to="/vehicles/new">+ Fahrzeug anlegen</Link>
      </div>
      {sold.length > 0 && (
        <div className="section">
          <button className="link" onClick={() => setShowSold(!showSold)}>{showSold ? "Verkaufte ausblenden" : `Verkaufte Fahrzeuge (${sold.length})`}</button>
          {showSold && <div className="vehicle-grid" style={{ marginTop: "0.8rem" }}>{sold.map((v) => <VehicleTile key={v.id} v={v} />)}</div>}
        </div>
      )}
    </>
  );
}

function VehicleTile({ v }) {
  const next = v.next ? dueText(v.next) : null;
  return (
    <Link className={`tile vehicle-tile${v.sold ? "" : " dark"}`} to={`/vehicles/${v.id}`}>
      <div style={{ position: "relative" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem", flexWrap: "wrap" }}>
          <span className="name">{v.name}</span><Plate plate={v.plate} />
        </div>
        <div className="sub">{[[v.make, v.model].filter(Boolean).join(" "), v.year, v.fuel_label].filter(Boolean).join(" · ")}</div>
        {v.access && v.access !== "owner" && <div className="share-tag">geteilt von {v.shared_by}{v.access === "view" ? ", nur ansehen" : ""}</div>}
      </div>
      <VehicleArt body={v.body} icon={v.icon} />
      <div className="foot">
        <span className="km">{v.odometer != null ? `${fmtKm(v.odometer)} km` : "–"}</span>
        {v.sold ? <span className="sub">verkauft</span> : v.due ? <Status status="due" label={`${v.due} fällig`} />
          : v.soon ? <Status status="soon" label={`${v.soon} bald fällig`} />
          : next ? <span className="sub">{v.next.title}: {next.main}</span> : null}
      </div>
    </Link>
  );
}

// ---------- Anlegen und Bearbeiten ----------

export function vehicleBody(f) {
  return {
    name: f.name.trim(), make: strOrNull(f.make), model: strOrNull(f.model), variant: strOrNull(f.variant), body: f.body,
    fuel: f.fuel, transmission: f.transmission, icon: f.icon || null, year: numOrNull(f.year), first_registration: f.first_registration || null,
    plate: strOrNull(f.plate), vin: strOrNull(f.vin), engine_code: strOrNull(f.engine_code), power_kw: numOrNull(f.power_kw),
    tank_liters: numOrNull(f.tank_liters), purchase_date: f.purchase_date || null, purchase_price: numOrNull(f.purchase_price),
    purchase_km: numOrNull(f.purchase_km), sold_date: f.sold_date || null, sale_price: numOrNull(f.sale_price), notes: strOrNull(f.notes),
  };
}

export function vehicleState(v = {}) {
  const s = (x) => x ?? "";
  return {
    name: s(v.name), make: s(v.make), model: s(v.model), variant: s(v.variant), body: v.body ?? "kombi", fuel: v.fuel ?? "benzin",
    transmission: v.transmission ?? "manuell", icon: v.icon ?? "", year: s(v.year), first_registration: s(v.first_registration), plate: s(v.plate),
    vin: s(v.vin), engine_code: s(v.engine_code), power_kw: s(v.power_kw), tank_liters: s(v.tank_liters),
    purchase_date: s(v.purchase_date), purchase_price: s(v.purchase_price), purchase_km: s(v.purchase_km),
    sold_date: s(v.sold_date), sale_price: s(v.sale_price), notes: s(v.notes),
  };
}

export function VehicleFields({ f, set, full }) {
  return (
    <>
      <div className="grid-2">
        <Field label="Name" hint="So erscheint es überall, z. B. „Sharan“"><input required value={f.name} onChange={set("name")} /></Field>
        <Field label="Kennzeichen"><input value={f.plate} onChange={set("plate")} placeholder="HH-AB 123" autoCapitalize="characters" /></Field>
        <Field label="Marke"><input value={f.make} onChange={set("make")} /></Field>
        <Field label="Modell"><input value={f.model} onChange={set("model")} /></Field>
        <Field label="Bauform">
          <select value={f.body} onChange={set("body")}>{Object.entries(BODIES).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        </Field>
        <Field label="Antrieb">
          <select value={f.fuel} onChange={set("fuel")}>{Object.entries(FUELS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        </Field>
        <div className="field span-all">
          <Segmented label="Getriebe" value={f.transmission} onChange={set("transmission")} options={[["manuell", "Schaltgetriebe"], ["automatik", "Automatik"]]} />
        </div>
        <div className="field span-all">
          <span className="field-label">Symbol</span>
          <IconPicker value={f.icon} body={f.body} onChange={set("icon")} />
        </div>
      </div>
      <details className="more" style={{ marginTop: "1rem" }} open={full}>
        <summary>Weitere Fahrzeugdaten</summary>
        <div className="grid-2">
          <Field label="Variante / Motor"><input value={f.variant} onChange={set("variant")} placeholder="2.0 TDI" /></Field>
          <Field label="Baujahr"><input inputMode="numeric" value={f.year} onChange={set("year")} /></Field>
          <Field label="Erstzulassung"><input type="date" value={f.first_registration} onChange={set("first_registration")} /></Field>
          <Field label="Leistung"><UnitInput unit="kW" inputMode="numeric" value={f.power_kw} onChange={set("power_kw")} /></Field>
          <Field label="Motorkennbuchstabe" hint="wichtig für Zahnriemen und Öl"><input value={f.engine_code} onChange={set("engine_code")} /></Field>
          <Field label="Tankinhalt"><UnitInput unit="l" inputMode="decimal" value={f.tank_liters} onChange={set("tank_liters")} /></Field>
          <Field label="Fahrzeug-Identnummer (FIN)" className="span-all"><input value={f.vin} onChange={set("vin")} maxLength={17} spellCheck={false} /></Field>
          <Field label="Gekauft am"><input type="date" value={f.purchase_date} onChange={set("purchase_date")} /></Field>
          <Field label="Kaufpreis"><UnitInput unit="€" inputMode="decimal" value={f.purchase_price} onChange={set("purchase_price")} /></Field>
          <Field label="Kilometerstand beim Kauf"><UnitInput unit="km" inputMode="numeric" value={f.purchase_km} onChange={set("purchase_km")} /></Field>
          {full && <>
            <Field label="Verkauft am" hint="Verkaufte Fahrzeuge wandern ins Archiv"><input type="date" value={f.sold_date} onChange={set("sold_date")} /></Field>
            <Field label="Verkaufspreis"><UnitInput unit="€" inputMode="decimal" value={f.sale_price} onChange={set("sale_price")} /></Field>
          </>}
          <Field label="Notizen" className="span-all"><textarea value={f.notes} onChange={set("notes")} /></Field>
        </div>
      </details>
    </>
  );
}

export function NewVehicle() {
  const navigate = useNavigate();
  const { bump } = useData();
  const [f, set, setF] = useForm({ ...vehicleState(), current_km: "", hu_due: "", default_plan: true });
  const [busy, setBusy] = useState(false);
  const [profile, setProfile] = useState(null);
  const [recognized, setRecognized] = useState(false);
  const touched = useRef(false);
  const year = numOrNull(f.year) || (f.first_registration ? Number(f.first_registration.slice(0, 4)) : null);
  const plan = usePlanSuggestion(profile?.model ? profile : null, year);

  // Modell aus Marke, Modell und Motorkennbuchstaben erkennen, solange niemand selbst gewählt hat
  useEffect(() => {
    if (touched.current || !(f.make || f.model)) return;
    const t = setTimeout(() => {
      api.post("/models/guess", { make: f.make, model: f.model, variant: f.variant, year, engine_code: f.engine_code,
        fuel: f.fuel, transmission: f.transmission, body: f.body })
        .then((r) => { if (!touched.current) { setProfile(r.profile); setRecognized(!!r.profile); } }).catch(() => {});
    }, 500);
    return () => clearTimeout(t);
  }, [f.make, f.model, f.variant, f.engine_code, year]); // eslint-disable-line react-hooks/exhaustive-deps

  // Der gewählte Motor und das Getriebe bestimmen Antrieb und Getriebeart
  useEffect(() => {
    if (!plan) return;
    setF((old) => ({
      ...old,
      fuel: profile?.engine ? plan.fuel : old.fuel,
      transmission: plan.transmission,
      body: plan.body === "camper" || old.body === "kombi" ? plan.body : old.body,
    }));
  }, [plan]); // eslint-disable-line react-hooks/exhaustive-deps
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      // Die HU ist bis zum Ende des Monats auf der Plakette gültig
      const hu = f.hu_due ? (() => { const [y, m] = f.hu_due.split("-").map(Number); return `${f.hu_due}-${String(new Date(y, m, 0).getDate()).padStart(2, "0")}`; })() : null;
      const v = await api.post("/vehicles", { ...vehicleBody(f), current_km: numOrNull(f.current_km), hu_due: hu, default_plan: f.default_plan,
        profile: profile?.model ? profile : null });
      toast(`${v.name} angelegt`, { detail: f.default_plan ? "Der Wartungsplan steht. Trag ein, was zuletzt gemacht wurde." : null });
      bump();
      navigate(`/vehicles/${v.id}`);
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} style={{ maxWidth: 720 }}>
      <div className="page-head">
        <div><h1>Fahrzeug anlegen</h1><p>Name, Antrieb und Bauform genügen. Mit einem Foto vom Fahrzeugschein füllt sich der Rest fast von selbst.</p></div>
        <ScanButton onResult={(data) => setF((old) => {
          const next = applyScan(old, data, false);
          if (!old.name && (data.make || data.plate)) next.name = data.make ? `${data.make}${data.year ? " " + data.year : ""}` : data.plate;
          return next;
        })} />
      </div>
      <div className="panel"><VehicleFields f={f} set={set} /></div>
      <div className="panel">
        <h2 style={{ marginBottom: "0.3rem" }}>Modell und Intervalle</h2>
        <p className="muted small" style={{ marginTop: 0 }}>
          {recognized && profile?.model ? "Aus deinen Angaben erkannt. Prüf Motor und Getriebe, dann stimmen Zahnriemen, Öl und Inspektion."
            : "Wähl dein Modell, dann schlägt CarHelper Zahnriemen-, Öl- und Inspektionsintervalle passend zum Motor vor. Ohne Modell gibt es den allgemeinen Plan."}
        </p>
        <ModelPicker value={profile ?? { model: null }} year={year}
          hints={{ engine_code: f.engine_code, fuel: f.fuel, transmission: f.transmission }}
          onChange={(p) => { touched.current = true; setRecognized(false); setProfile(p); }} />
        {profile?.model && <PlanList plan={plan} />}
      </div>
      <div className="panel">
      <h2 style={{ marginBottom: "0.8rem" }}>Ausgangslage</h2>
      <div className="grid-2">
        <Field label="Kilometerstand heute"><UnitInput unit="km" inputMode="numeric" value={f.current_km} onChange={set("current_km")} /></Field>
        <Field label="HU fällig" hint="Monat und Jahr von der Plakette"><input type="month" value={f.hu_due} onChange={set("hu_due")} /></Field>
        <label className="check span-all">
          <input type="checkbox" checked={f.default_plan} onChange={set("default_plan")} />
          {profile?.model ? "Wartungsplan aus der Modelldatenbank anlegen" : <>Standard-Wartungsplan anlegen (passend zu {FUELS[f.fuel]}, {f.transmission === "automatik" ? "Automatik" : "Schaltgetriebe"}{f.body === "camper" ? " und Wohnaufbau" : ""})</>}
        </label>
      </div>
      </div>
      <div className="actions">
        <button className="btn primary" disabled={busy}>{busy ? "Lege an …" : "Fahrzeug anlegen"}</button>
        <Link className="btn ghost" to="/vehicles">Abbrechen</Link>
      </div>
    </form>
  );
}
