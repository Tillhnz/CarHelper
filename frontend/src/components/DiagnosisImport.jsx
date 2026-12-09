import { useRef, useState } from "react";
import { api, upload } from "../api.js";
import { toast, useData } from "./feedback.jsx";
import { Field, Icon, Sheet, UnitInput, numOrNull } from "./ui.jsx";
import { fmtKm, today } from "../format.js";

/** Carly-Bericht (PDF, Bildschirmfoto oder Text) hochladen, Codes prüfen und übernehmen. */
export default function DiagnosisImport({ v, className = "btn small" }) {
  const ref = useRef(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const pick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    try {
      setResult(await upload(`/vehicles/${v.id}/diagnosis/read`, file));
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <input ref={ref} type="file" accept="application/pdf,image/*,text/plain,.txt,.csv" hidden onChange={pick} />
      <button type="button" className={className} disabled={busy} onClick={() => ref.current?.click()}>
        <Icon name="upload" size={16} /> {busy ? "Lese Bericht …" : "Carly-Bericht hochladen"}
      </button>
      {result && <ImportSheet v={v} result={result} onClose={() => setResult(null)} />}
    </>
  );
}

function ImportSheet({ v, result, onClose }) {
  const { bump } = useData();
  const [picked, setPicked] = useState(() => Object.fromEntries(result.codes.map((c, i) => [i, !c.exists])));
  const [date, setDate] = useState(result.date || today());
  const [km, setKm] = useState(result.odometer != null ? String(result.odometer) : "");
  const [closeMissing, setCloseMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const chosen = result.codes.filter((_, i) => picked[i]);

  const save = async () => {
    setBusy(true);
    try {
      const r = await api.post(`/vehicles/${v.id}/diagnosis/import`, {
        codes: chosen.map(({ code, description, module, status }) => ({ code, description: description || null, module: module || null, status: status || null })),
        date, odometer: numOrNull(km), close_missing: closeMissing,
      });
      const parts = [r.added && `${r.added} neu`, r.skipped && `${r.skipped} schon offen`, r.closed && `${r.closed} als behoben markiert`].filter(Boolean);
      toast(parts.length ? `Fehlercodes: ${parts.join(", ")}` : "Nichts zu übernehmen", { detail: r.reading ? "Der Kilometerstand ist mit eingetragen." : null });
      bump();
      onClose();
    } catch (err) {
      toast(err.message, { error: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Sheet title={result.carly ? "Carly-Bericht" : "Diagnose-Bericht"} onClose={onClose}>
      {result.notes.map((n) => <p key={n} className="small notice">{n}</p>)}
      {result.codes.length > 0 && (
        <ul className="diff-list">
          {result.codes.map((c, i) => (
            <li key={`${c.code}-${i}`}>
              <label className="diff-row">
                <input type="checkbox" checked={!!picked[i]} onChange={(e) => setPicked({ ...picked, [i]: e.target.checked })} />
                <span className="diff-main">
                  <span className="diff-title"><span className="num">{c.code}</span> {c.exists && <span className="tag same">schon offen</span>}
                    {c.status && <span className={`tag ${c.status === "aktiv" ? "update" : "add"}`}>{c.status}</span>}</span>
                  <span className="small">{c.description || c.known || "ohne Beschreibung"}</span>
                  {(c.module || c.area) && <span className="muted small diff-hint">{c.module || c.area}</span>}
                </span>
              </label>
            </li>
          ))}
        </ul>
      )}
      <div className="grid-2" style={{ marginTop: "1rem" }}>
        <Field label="Datum des Berichts"><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        <Field label="Kilometerstand" hint={v.odometer != null ? `zuletzt ${fmtKm(v.odometer)} km` : null}>
          <UnitInput unit="km" inputMode="numeric" value={km} onChange={(e) => setKm(e.target.value)} />
        </Field>
        <label className="check span-all">
          <input type="checkbox" checked={closeMissing} onChange={(e) => setCloseMissing(e.target.checked)} />
          Offene Codes, die im Bericht fehlen, als behoben markieren (nur, wenn alle Steuergeräte ausgelesen wurden)
        </label>
      </div>
      <div className="actions">
        <button className="btn primary" disabled={busy || (!chosen.length && !closeMissing && !km)} onClick={save}>
          {busy ? "Übernehme …" : chosen.length ? `${chosen.length} ${chosen.length === 1 ? "Code" : "Codes"} übernehmen` : "Übernehmen"}
        </button>
        <button className="btn ghost" onClick={onClose}>Abbrechen</button>
      </div>
    </Sheet>
  );
}
