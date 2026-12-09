import { useEffect, useState } from "react";
import { api } from "../api.js";
import { DtcForm, ExpenseForm, FuelForm, ReadingForm, ServiceForm } from "./forms.jsx";
import { Icon, Sheet } from "./ui.jsx";

export const KINDS = [
  ["fuel", "Tanken", "fuel"],
  ["service", "Wartung", "wrench"],
  ["expense", "Kosten", "euro"],
  ["reading", "km-Stand", "odo"],
  ["dtc", "Fehler", "alert"],
];
const FORMS = { fuel: FuelForm, service: ServiceForm, expense: ExpenseForm, reading: ReadingForm, dtc: DtcForm };
const TITLES = { fuel: "Tanken erfassen", service: "Wartung erfassen", expense: "Kosten erfassen", reading: "Kilometerstand erfassen", dtc: "Fehlercode erfassen" };

/** Das Erfassen-Blatt: Art wählen, Fahrzeug ist vorausgewählt, nur das Nötige fragen. */
export default function Capture({ kind: initialKind = "fuel", vehicleId, preset, entry, suggestionId, onClose, onSaved }) {
  const [kind, setKind] = useState(initialKind);
  const [vehicles, setVehicles] = useState(null);
  const [vid, setVid] = useState(vehicleId ?? null);

  useEffect(() => {
    api.get("/vehicles").then((vs) => {
      const active = vs.filter((v) => (!v.sold || v.id === vehicleId) && v.access !== "view");
      setVehicles(active);
      if (vid == null) api.get("/me").then((me) => setVid(active.find((v) => v.id === me.last_vehicle_id)?.id ?? active[0]?.id ?? null));
    }).catch(() => setVehicles([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const vehicle = vehicles?.find((v) => v.id === vid);
  const Form = FORMS[kind];
  const done = async (res) => {
    // Kam das Formular aus dem Eingang, den Vorschlag mit dem neuen Eintrag verknüpfen
    if (suggestionId && res?.id) {
      await api.post(`/inbox/${suggestionId}/link`, { entry_type: kind, entry_id: res.id }).catch(() => {});
    }
    onSaved?.(res);
    onClose();
  };

  return (
    <Sheet title={entry ? TITLES[kind].replace("erfassen", "bearbeiten") : TITLES[kind]} onClose={onClose}>
      {!entry && !suggestionId && (
        <div className="kind-picker" role="group" aria-label="Was erfassen?">
          {KINDS.map(([k, label, icon]) => (
            <button type="button" key={k} aria-pressed={kind === k} onClick={() => setKind(k)}>
              <Icon name={icon} size={22} />{label}
            </button>
          ))}
        </div>
      )}
      {vehicles == null ? <p className="muted">Lade …</p> : vehicles.length === 0 ? (
        <p>Lege zuerst ein Fahrzeug an.</p>
      ) : (
        <>
          {vehicles.length > 1 && !entry && (
            <label className="field" style={{ marginBottom: "1rem" }}>
              <span>Fahrzeug</span>
              <select value={vid ?? ""} onChange={(e) => setVid(Number(e.target.value))}>
                {vehicles.map((v) => <option key={v.id} value={v.id}>{v.name}{v.plate ? ` (${v.plate})` : ""}</option>)}
              </select>
            </label>
          )}
          {vehicle && <Form key={`${kind}-${vehicle.id}`} vehicle={vehicle} entry={entry} preset={kind === initialKind ? preset : undefined} onDone={done} onCancel={onClose} />}
        </>
      )}
    </Sheet>
  );
}
