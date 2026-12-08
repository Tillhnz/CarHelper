import { useState } from "react";
import { api } from "../api.js";
import { toast, useData, useLoad } from "../components/feedback.jsx";
import { Field, Icon } from "../components/ui.jsx";
import { fmtDateTime } from "../format.js";

/** Einstellungen → Verbindungen: Paperless, Home Assistant, Tankerkönig und die automatische Übernahme. */
export default function Connections() {
  const { bump } = useData();
  const { data, reload } = useLoad(() => api.get("/integrations"));
  const [f, setF] = useState(null);
  const [busy, setBusy] = useState(null);
  if (!data) return <section className="panel"><h2>Verbindungen</h2><p className="muted">Lade …</p></section>;
  const form = f ?? {
    auto_accept: data.auto_accept, paperless_url: data.paperless.url ?? "", paperless_token: "", paperless_tag: data.paperless.tag ?? "Auto",
    ha_url: data.ha.url ?? "", ha_token: "", tk_key: "",
  };
  const set = (k) => (e) => setF({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const save = async (e, clear = []) => {
    e?.preventDefault?.();
    try {
      await api.put("/integrations", { ...form, paperless_url: form.paperless_url || null, ha_url: form.ha_url || null, clear });
      setF(null);
      toast(clear.length ? "Verbindung getrennt" : "Verbindungen gespeichert");
      reload();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const run = async (key, fn, ok) => {
    setBusy(key);
    try { const r = await fn(); toast(ok(r)); bump(); } catch (err) { toast(err.message, { error: true }); } finally { setBusy(null); }
  };

  return (
    <form onSubmit={save}>
      <section className="panel conn">
        <div className="conn-head"><h2>Automatisch übernehmen</h2></div>
        <label className="check">
          <input type="checkbox" checked={form.auto_accept} onChange={set("auto_accept")} />
          Eindeutige Einträge ohne Rückfrage speichern und per ntfy melden
        </label>
        <p className="muted small" style={{ margin: 0 }}>Eindeutig heißt: Fahrzeug erkannt und alle Pflichtwerte vorhanden, etwa Tankbeleg plus Kilometerstand vom Adapter. Alles andere landet im Eingang.</p>
      </section>

      <section className="panel conn">
        <div className="conn-head">
          <h2>Paperless-ngx</h2>
          <span className={`conn-state${data.paperless.token_set ? " on" : ""}`}>{data.paperless.token_set ? "verbunden" : "nicht verbunden"}</span>
        </div>
        <p className="muted small" style={{ margin: 0 }}>Tankquittungen, Werkstattrechnungen, Versicherung und Steuer: Belege mit dem Tag unten werden gelesen und eingetragen.</p>
        <div className="grid-2">
          <Field label="Adresse" className="span-all"><input type="url" placeholder="https://paperless.all-heinzen.de" value={form.paperless_url} onChange={set("paperless_url")} /></Field>
          <Field label="API-Token" hint={data.paperless.token_set ? "Gespeichert. Leer lassen, um ihn zu behalten." : "In Paperless: Profil → API-Auth-Token"}>
            <input type="password" autoComplete="off" value={form.paperless_token} onChange={set("paperless_token")} />
          </Field>
          <Field label="Tag für Auto-Belege"><input value={form.paperless_tag} onChange={set("paperless_tag")} /></Field>
        </div>
        {data.paperless.webhook && (
          <>
            <ol className="steps">
              <li>In Paperless den Tag <strong>{data.paperless.tag}</strong> anlegen, am besten mit automatischer Zuweisung („Auto: Beliebiges Wort“, z. B. Kennzeichen, Aral, Shell, Inspektion).</li>
              <li>Für sofortiges Abholen: Arbeitsablauf → Auslöser <strong>Dokument hinzugefügt</strong> mit diesem Tag → Aktion <strong>Webhook</strong> an die Adresse unten. Parameter braucht es nicht. Ohne Webhook holt CarHelper alle 10 Minuten ab.</li>
            </ol>
            <div className="copy">
              <code>{data.paperless.webhook}</code>
              <button type="button" className="btn small" onClick={() => navigator.clipboard?.writeText(data.paperless.webhook).then(() => toast("Kopiert"))}>Kopieren</button>
            </div>
            {data.paperless.checked && <p className="muted small" style={{ margin: 0 }}>Zuletzt abgeholt {fmtDateTime(data.paperless.checked)}</p>}
          </>
        )}
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn primary">Speichern</button>
          {data.paperless.token_set && <>
            <button type="button" className="btn" disabled={busy} onClick={() => run("pt", () => api.post("/integrations/paperless/test"), (r) => r.tag_found ? `Verbunden: ${r.documents} Belege mit dem Tag` : "Verbunden, aber den Tag gibt es noch nicht")}>Testen</button>
            <button type="button" className="btn" disabled={busy} onClick={() => run("ps", () => api.post("/integrations/paperless/sync"), (r) => r.imported ? `${r.imported} neue Belege gelesen` : "Keine neuen Belege")}>Jetzt abholen</button>
            <button type="button" className="btn ghost" disabled={busy} onClick={() => window.confirm("Alle älteren Belege mit dem Tag einlesen? Sie landen im Eingang oder werden übernommen.") && run("pb", () => api.post("/integrations/paperless/sync?backfill=true"), (r) => `${r.imported} Belege gelesen`)}>Ältere Belege nachholen</button>
            <span className="spacer" />
            <button type="button" className="btn ghost danger" onClick={(e) => save(e, ["paperless"])}>Trennen</button>
          </>}
        </div>
      </section>

      <section className="panel conn">
        <div className="conn-head">
          <h2>Home Assistant</h2>
          <span className={`conn-state${data.ha.token_set ? " on" : ""}`}>{data.ha.token_set ? "verbunden" : "nicht verbunden"}</span>
        </div>
        <p className="muted small" style={{ margin: 0 }}>Liest Kilometerstand, Tankfüllstand, Bordspannung und Standort aus HA-Entitäten, z. B. vom WiCAN, der FordPass-Integration oder der Handy-App. Welche Entität zu welchem Fahrzeug gehört, stellst du beim Fahrzeug unter „OBD“ ein.</p>
        <div className="grid-2">
          <Field label="Adresse"><input type="url" placeholder="http://homeassistant.local:8123" value={form.ha_url} onChange={set("ha_url")} /></Field>
          <Field label="Langlebiges Zugriffstoken" hint={data.ha.token_set ? "Gespeichert. Leer lassen, um es zu behalten." : "In HA: Profil → Sicherheit → Token erstellen"}>
            <input type="password" autoComplete="off" value={form.ha_token} onChange={set("ha_token")} />
          </Field>
        </div>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn primary">Speichern</button>
          {data.ha.token_set && <>
            <button type="button" className="btn" disabled={busy} onClick={() => run("ht", () => api.post("/integrations/ha/test"), (r) => `Verbunden mit ${r.name ?? "Home Assistant"} ${r.version ?? ""}`)}>Testen</button>
            <span className="spacer" />
            <button type="button" className="btn ghost danger" onClick={(e) => save(e, ["ha"])}>Trennen</button>
          </>}
        </div>
      </section>

      <section className="panel conn">
        <div className="conn-head">
          <h2>Tankerkönig</h2>
          <span className={`conn-state${data.tk.key_set ? " on" : ""}`}>{data.tk.key_set ? "eingerichtet" : "nicht eingerichtet"}</span>
        </div>
        <p className="muted small" style={{ margin: 0 }}>Erkennt der Adapter eine Tankung, holt CarHelper Tankstelle und Literpreis am Standort. Den kostenlosen Schlüssel gibt es bei tankerkoenig.de (Tab „API-Key“).</p>
        <div className="grid-2">
          <Field label="API-Schlüssel" hint={data.tk.key_set ? "Gespeichert. Leer lassen, um ihn zu behalten." : null}>
            <input type="password" autoComplete="off" value={form.tk_key} onChange={set("tk_key")} />
          </Field>
        </div>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn primary">Speichern</button>
          {data.tk.key_set && <>
            <button type="button" className="btn" disabled={busy} onClick={() => run("tt", () => api.post("/integrations/tk/test"), () => "Schlüssel funktioniert")}>Testen</button>
            <span className="spacer" />
            <button type="button" className="btn ghost danger" onClick={(e) => save(e, ["tk"])}>Entfernen</button>
          </>}
        </div>
      </section>
      {!data.ocr && <p className="muted small"><Icon name="camera" size={14} /> Texterkennung für den Fahrzeugschein ist auf diesem Server nicht installiert.</p>}
    </form>
  );
}
