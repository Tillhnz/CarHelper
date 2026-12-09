import { useState } from "react";
import { Link } from "react-router-dom";
import { api, download, setToken } from "../api.js";
import { toast } from "../components/feedback.jsx";
import { Field, Segmented, useForm } from "../components/ui.jsx";
import { getTheme, setTheme } from "../theme.js";
import Connections from "./Connections.jsx";
import Updates from "./Updates.jsx";

export default function Settings({ user, onChange, onLogout }) {
  const [theme, setThemeState] = useState(getTheme());
  const [f, set] = useForm({ ntfy_topic: user.ntfy_topic ?? "", reminders: user.reminders });
  const [pw, setPw] = useForm({ current: "", next: "" });
  const [name, setName] = useState(user.name ?? "");
  const saveName = async (e) => {
    e.preventDefault();
    try { const r = await api.put("/me/name", { name }); onChange({ ...user, name: r.name }); toast("Name gespeichert"); }
    catch (err) { toast(err.message, { error: true }); }
  };

  const saveNtfy = async (e) => {
    e.preventDefault();
    try {
      onChange(await api.put("/settings", { ntfy_topic: f.ntfy_topic || null, reminders: f.reminders }));
      toast("Erinnerungen gespeichert");
    } catch (err) { toast(err.message, { error: true }); }
  };
  const test = async () => {
    try { await api.post("/settings/ntfy-test"); toast("Testnachricht gesendet"); } catch (err) { toast(err.message, { error: true }); }
  };
  const changePw = async (e) => {
    e.preventDefault();
    try {
      const r = await api.put("/auth/password", { current_password: pw.current, new_password: pw.next });
      setToken(r.access_token);
      toast("Passwort geändert", { detail: "Andere Geräte sind jetzt abgemeldet." });
    } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async () => {
    const password = window.prompt("Konto mit allen Fahrzeugen und Einträgen löschen? Zum Bestätigen dein Passwort eingeben.");
    if (!password) return;
    try { await api.post("/me/delete", { password }); onLogout(); } catch (err) { toast(err.message, { error: true }); }
  };

  return (
    <div style={{ maxWidth: 760 }}>
      <div className="page-head"><div><h1>Einstellungen</h1><p>{user.email}</p></div><button className="btn" onClick={onLogout}>Abmelden</button></div>

      <section className="panel">
        <h2 style={{ marginBottom: "0.4rem" }}>Profil</h2>
        <form onSubmit={saveName} className="grid-2">
          <Field label="Dein Name" hint="Erscheint als Fahrer im Fahrtenbuch und bei geteilten Fahrzeugen">
            <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="given-name" />
          </Field>
          <div className="actions" style={{ marginTop: 0, alignSelf: "end" }}><button className="btn">Speichern</button></div>
        </form>
        {user.is_admin && (
          <div className="actions">
            <Link className="btn" to="/users">Nutzer verwalten und einladen</Link>
          </div>
        )}
      </section>

      <section className="panel">
        <h2 style={{ marginBottom: "0.4rem" }}>Erinnerungen</h2>
        <p className="muted">Einmal am Tag meldet CarHelper per ntfy, was bald oder jetzt fällig wird – jeden Punkt nur einmal je Stufe. Eine schwache Batterie meldet der OBD-Adapter sofort.</p>
        {!user.reminders_enabled && <p className="alert soon">Auf diesem Server sind Erinnerungen abgeschaltet (REMINDERS_ENABLED).</p>}
        <form onSubmit={saveNtfy} className="grid-2">
          <Field label="ntfy-Thema" hint={`Server: ${user.ntfy_server}. Abonniere dasselbe Thema in der ntfy-App.`} className="span-all">
            <input value={f.ntfy_topic} onChange={set("ntfy_topic")} placeholder="z. B. carhelper-till-8k2f" />
          </Field>
          <label className="check span-all"><input type="checkbox" checked={f.reminders} onChange={set("reminders")} /> Erinnerungen senden</label>
          <div className="span-all actions" style={{ marginTop: 0 }}>
            <button className="btn primary">Speichern</button>
            {user.ntfy_topic && <button type="button" className="btn" onClick={test}>Testnachricht</button>}
          </div>
        </form>
      </section>

      <h2 className="section" style={{ margin: "2rem 0.2rem 0.8rem" }}>Verbindungen</h2>
      <Connections />

      {user.is_admin && <><h2 className="section" style={{ margin: "2rem 0.2rem 0.8rem" }}>Server</h2><Updates /></>}

      <section className="panel">
        <h2 style={{ marginBottom: "0.8rem" }}>Darstellung</h2>
        <Segmented label="Darstellung" value={theme} onChange={(m) => { setTheme(m); setThemeState(m); }}
          options={[["auto", "Wie das Gerät"], ["light", "Hell"], ["dark", "Dunkel"]]} />
      </section>

      <section className="panel">
        <h2 style={{ marginBottom: "0.8rem" }}>Passwort ändern</h2>
        <form onSubmit={changePw} className="grid-2">
          <Field label="Aktuelles Passwort"><input type="password" autoComplete="current-password" required value={pw.current} onChange={setPw("current")} /></Field>
          <Field label="Neues Passwort" hint="Mindestens 10 Zeichen"><input type="password" autoComplete="new-password" minLength={10} required value={pw.next} onChange={setPw("next")} /></Field>
          <div className="span-all"><button className="btn">Passwort ändern</button></div>
        </form>
      </section>

      <section className="panel">
        <h2 style={{ marginBottom: "0.4rem" }}>Meine Daten</h2>
        <p className="muted">Alle Fahrzeuge und Einträge als JSON-Datei.</p>
        <div className="actions">
          <button className="btn" onClick={() => download("/me/export", "carhelper.json").catch((e) => toast(e.message, { error: true }))}>Daten exportieren</button>
          <button className="btn" onClick={async () => { const r = await api.post("/auth/logout-all"); setToken(r.access_token); toast("Andere Geräte abgemeldet"); }}>Auf anderen Geräten abmelden</button>
          <span className="spacer" />
          <button className="btn ghost danger" onClick={remove}>Konto löschen</button>
        </div>
      </section>
    </div>
  );
}
