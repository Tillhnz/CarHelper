import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { toast } from "../components/feedback.jsx";
import { fmtDate, fmtDateTime } from "../format.js";

/** Einstellungen → Updates: Version, nach Updates suchen, einspielen, Sicherungen. Nur für Administratoren. */
export default function Updates() {
  const [st, setSt] = useState(null);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [watching, setWatching] = useState(false);

  const load = useCallback(async (check = false) => {
    try {
      const r = await api.get(`/admin/update${check ? "?check=true" : ""}`);
      setSt(r);
      setError("");
      return r;
    } catch (e) {
      setError(e.message);
      return null;
    }
  }, []);

  useEffect(() => { load(true); }, [load]);

  // Während des Updates regelmäßig nachfragen. Das Backend startet dabei kurz neu, Fehler sind dann normal.
  useEffect(() => {
    if (!watching) return undefined;
    const id = setInterval(async () => {
      try {
        const r = await api.get("/admin/update");
        setSt(r);
        setError("");
        if (r.job.state === "done") { setWatching(false); setTimeout(() => window.location.reload(), 1500); }
        if (r.job.state === "failed") setWatching(false);
      } catch {
        setError("");
      }
    }, 3000);
    return () => clearInterval(id);
  }, [watching]);

  const check = async () => { setChecking(true); await load(true); setChecking(false); };
  const start = async () => {
    if (!window.confirm("CarHelper jetzt aktualisieren? Die Seite ist dabei ein bis zwei Minuten nicht erreichbar. Deine Daten bleiben erhalten.")) return;
    try {
      await api.post("/admin/update");
      setWatching(true);
      setSt((s) => ({ ...s, job: { ...(s?.job || {}), state: "running", log: "", error: null } }));
    } catch (e) { setError(e.message); }
  };

  const v = st?.version;
  const job = st?.job;
  const busy = watching || job?.state === "running" || job?.state === "restarting";
  return (
    <>
      <section className="panel conn" id="updates">
        <div className="conn-head">
          <h2>Updates</h2>
          {st?.behind === 0 && <span className="conn-state on">aktuell</span>}
          {st?.behind > 0 && <span className="conn-state" style={{ background: "var(--sig-wash)", color: "var(--sig)" }}>{st.behind} neu</span>}
        </div>
        {v && <p style={{ margin: 0 }}>Installiert: <strong>{v.commit}</strong> <span className="muted small">vom {fmtDate(v.date)} · {v.subject}</span></p>}
        {st?.dirty && <p className="alert" style={{ margin: 0 }}>Im Projektordner gibt es lokale Änderungen. Das Update bricht dann ab.</p>}
        {st?.check_error && <p className="alert" role="alert" style={{ margin: 0 }}>{st.check_error}</p>}
        {st?.behind > 0 && (
          <ul className="update-list" style={{ margin: 0 }}>{st.changes.map((c) => <li key={c}>{c}</li>)}</ul>
        )}
        {busy && <p className="alert info" role="status" style={{ margin: 0 }}>{job?.state === "restarting" ? "Starte neu … die Seite lädt gleich von selbst." : "Update läuft … Datenbank sichern, neue Version holen und bauen. Das dauert einige Minuten."}</p>}
        {job?.state === "failed" && <p className="alert" role="alert" style={{ margin: 0 }}>{job.error}</p>}
        {job?.state === "failed" && job.log && <details className="more"><summary>Protokoll</summary><pre className="small" style={{ whiteSpace: "pre-wrap", overflow: "auto", maxHeight: 240 }}>{job.log}</pre></details>}
        {error && <p className="alert soon" role="alert" style={{ margin: 0 }}>{error}</p>}
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn primary" onClick={start} disabled={busy || !st || st?.behind === 0}>Jetzt aktualisieren</button>
          <button className="btn" onClick={check} disabled={busy || checking}>{checking ? "Prüfe …" : "Nach Updates suchen"}</button>
        </div>
        <p className="muted small" style={{ margin: 0 }}>Vor jedem Update wird die Datenbank gesichert. Springt die neue Version nicht an, geht CarHelper automatisch zur vorherigen zurück. Neue Versionen meldet CarHelper auch per ntfy, wenn ein Thema eingetragen ist.</p>
      </section>
      <Backups />
    </>
  );
}

function Backups() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get("/admin/backups").then((r) => { setItems(r.items); setError(""); }).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);
  const create = async () => {
    setBusy(true);
    try { const r = await api.post("/admin/backups"); toast("Sicherung angelegt", { detail: r.name }); load(); } catch (e) { toast(e.message, { error: true }); } finally { setBusy(false); }
  };
  const size = (b) => (b > 1e6 ? `${(b / 1e6).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(b / 1e3))} kB`);
  return (
    <section className="panel conn">
      <div className="conn-head"><h2>Sicherungen</h2></div>
      <p className="muted small" style={{ margin: 0 }}>Liegen auf dem Server im Ordner backups (oder BACKUP_DIR), die letzten 14 bleiben. Zurückspielen mit ./install.sh restore.</p>
      {error ? <p className="muted small" style={{ margin: 0 }}>{error}</p> : items && (
        items.length === 0 ? <p className="muted" style={{ margin: 0 }}>Noch keine Sicherung.</p> : (
          <ul className="rows">{items.slice(0, 5).map((b) => (
            <li key={b.name} className="row" style={{ gridTemplateColumns: "1fr auto" }}>
              <span className="main-col"><span className="title">{fmtDateTime(b.at)}</span><span className="sub" style={{ display: "block" }}>{b.name}</span></span>
              <span className="right sub">{size(b.bytes)}</span>
            </li>
          ))}</ul>
        )
      )}
      <div className="actions" style={{ marginTop: 0 }}><button className="btn" onClick={create} disabled={busy || !!error}>{busy ? "Sichere …" : "Jetzt sichern"}</button></div>
    </section>
  );
}
