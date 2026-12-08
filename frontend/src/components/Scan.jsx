import { useRef, useState } from "react";
import { upload } from "../api.js";
import { toast } from "./feedback.jsx";
import { Icon } from "./ui.jsx";

const LABELS = { plate: "Kennzeichen", vin: "FIN", first_registration: "Erstzulassung", year: "Baujahr", make: "Marke", fuel: "Antrieb", power_kw: "Leistung", body: "Bauform" };

/** Foto vom Fahrzeugschein aufnehmen oder wählen, Text erkennen, Felder vorausfüllen. */
export default function ScanButton({ onResult, className = "btn" }) {
  const ref = useRef(null);
  const [busy, setBusy] = useState(false);
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    try {
      const r = await upload("/scan/registration", file);
      const found = Object.keys(r.data).filter((k) => LABELS[k]);
      if (!found.length) toast("Nichts erkannt", { detail: "Fotografier den Schein gerade, hell und ohne Spiegelung.", error: true });
      else toast(`${found.length} Felder erkannt`, { detail: `${found.map((k) => LABELS[k]).join(", ")}. Bitte kurz prüfen.` });
      onResult(r.data, r.notes);
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <input ref={ref} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
      <button type="button" className={className} disabled={busy} onClick={() => ref.current?.click()}>
        <Icon name="camera" size={18} /> {busy ? "Lese Fahrzeugschein …" : "Fahrzeugschein scannen"}
      </button>
    </>
  );
}

/** Erkannte Werte ins Formular übernehmen; bei bestehenden Fahrzeugen nur leere Felder füllen. */
export function applyScan(form, data, onlyEmpty) {
  const next = { ...form };
  for (const [k, v] of Object.entries(data)) {
    if (!(k in next) || v == null) continue;
    if (onlyEmpty && next[k] !== "" && next[k] != null) continue;
    next[k] = String(v);
  }
  return next;
}
