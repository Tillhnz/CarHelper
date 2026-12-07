import { useEffect, useState } from "react";
import { api, setToken } from "../api.js";
import { Field, VehicleArt } from "../components/ui.jsx";

export default function Login({ onLoggedIn }) {
  const [cfg, setCfg] = useState(null);
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/config").then((c) => { setCfg(c); if (c.first_user) setMode("register"); }).catch(() => setCfg({}));
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api.post(mode === "login" ? "/auth/login" : "/auth/register", { email, password });
      setToken(r.access_token);
      await onLoggedIn();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <div className="tile dark login-art" aria-hidden="true">
        <div className="brand" style={{ color: "#fff" }}><i />CarHelper</div>
        <VehicleArt body="van" />
        <p className="tagline">Was dein Auto als Nächstes braucht.</p>
      </div>
      <form className="tile login-form" onSubmit={submit}>
        <h1>{mode === "login" ? "Anmelden" : cfg?.first_user ? "Konto einrichten" : "Konto anlegen"}</h1>
        {cfg?.first_user && <p className="muted" style={{ margin: 0 }}>Das erste Konto verwaltet diesen Server.</p>}
        <Field label="E-Mail"><input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Passwort" hint={mode === "register" ? "Mindestens 10 Zeichen" : null}>
          <input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required
            minLength={mode === "register" ? 10 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        {error && <p role="alert" style={{ color: "var(--due)", margin: 0, fontWeight: 600 }}>{error}</p>}
        <button className="btn primary block" disabled={busy}>{busy ? "Moment …" : mode === "login" ? "Anmelden" : "Konto anlegen"}</button>
        {cfg?.allow_registration && !cfg?.first_user && (
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "Neues Konto anlegen" : "Ich habe schon ein Konto"}
          </button>
        )}
      </form>
    </div>
  );
}
