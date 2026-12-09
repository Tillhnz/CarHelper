import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, setToken } from "../api.js";
import { Field, VehicleArt } from "../components/ui.jsx";

export default function Login({ onLoggedIn }) {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const invite = params.get("invite");
  const reset = params.get("reset");
  const [cfg, setCfg] = useState(null);
  const [inv, setInv] = useState(null);
  const [mode, setMode] = useState(reset ? "reset" : invite ? "register" : "login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/config").then((c) => { setCfg(c); if (c.first_user) setMode("register"); }).catch(() => setCfg({}));
    if (invite) api.get(`/auth/invite/${encodeURIComponent(invite)}`).then(setInv).catch((e) => { setInv({ error: e.message }); setMode("login"); });
  }, [invite]);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      let r;
      if (mode === "reset") r = await api.post("/auth/reset", { token: reset, password });
      else if (mode === "login") r = await api.post("/auth/login", { email, password });
      else r = await api.post("/auth/register", { email, password, name: name.trim() || null, invite: inv?.valid ? invite : null });
      setToken(r.access_token);
      // Bestehendes Konto plus Einladung mit Fahrzeug: gleich annehmen
      if (mode === "login" && inv?.valid && inv.vehicle) {
        try { await api.post(`/auth/invite/${encodeURIComponent(invite)}/accept`); } catch { /* bleibt sichtbar über den Link */ }
      }
      navigate("/", { replace: true });
      await onLoggedIn();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const canRegister = cfg?.allow_registration || inv?.valid;
  const title = mode === "reset" ? "Neues Passwort" : mode === "login" ? "Anmelden" : cfg?.first_user ? "Konto einrichten" : "Konto anlegen";
  return (
    <div className="login">
      <div className="tile dark login-art" aria-hidden="true">
        <div className="brand" style={{ color: "#fff" }}><i />CarHelper</div>
        <VehicleArt body="van" />
        <p className="tagline">Was dein Auto als Nächstes braucht.</p>
      </div>
      <form className="tile login-form" onSubmit={submit}>
        <h1>{title}</h1>
        {cfg?.first_user && <p className="muted" style={{ margin: 0 }}>Das erste Konto verwaltet diesen Server.</p>}
        {inv?.valid && (
          <p className="invite-note">
            {inv.from ? `${inv.from} lädt dich zu CarHelper ein` : "Du bist zu CarHelper eingeladen"}
            {inv.vehicle ? <> und teilt „{inv.vehicle}“ mit dir.</> : "."}
            {mode === "login" && inv.vehicle && " Nach dem Anmelden ist das Fahrzeug in deinem Konto."}
          </p>
        )}
        {inv?.error && <p role="alert" className="invite-note bad">{inv.error}</p>}
        {mode === "reset" && <p className="muted" style={{ margin: 0 }}>Leg ein neues Passwort fest. Danach bist du angemeldet, andere Geräte werden abgemeldet.</p>}
        {mode !== "reset" && <Field label="E-Mail"><input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>}
        {mode === "register" && (
          <Field label="Dein Name" hint="Erscheint als Fahrer im Fahrtenbuch">
            <input autoComplete="given-name" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
        )}
        <Field label={mode === "reset" ? "Neues Passwort" : "Passwort"} hint={mode !== "login" ? "Mindestens 10 Zeichen" : null}>
          <input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required
            minLength={mode !== "login" ? 10 : undefined} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        {error && <p role="alert" style={{ color: "var(--due)", margin: 0, fontWeight: 600 }}>{error}</p>}
        <button className="btn primary block" disabled={busy}>
          {busy ? "Moment …" : mode === "reset" ? "Passwort speichern" : mode === "login" ? "Anmelden" : "Konto anlegen"}
        </button>
        {mode !== "reset" && canRegister && !cfg?.first_user && (
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "Neues Konto anlegen" : "Ich habe schon ein Konto"}
          </button>
        )}
      </form>
    </div>
  );
}

/** Angemeldet einen Einladungslink geöffnet: Fahrzeug übernehmen. */
export function AcceptInvite() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const invite = params.get("invite");
  const [state, setState] = useState({ busy: true });
  useEffect(() => {
    if (!invite) { navigate("/", { replace: true }); return; }
    api.post(`/auth/invite/${encodeURIComponent(invite)}/accept`)
      .then((r) => navigate(r.vehicle_id ? `/vehicles/${r.vehicle_id}` : "/", { replace: true }))
      .catch((e) => setState({ error: e.message }));
  }, [invite, navigate]);
  return (
    <div className="empty" style={{ maxWidth: 520 }}>
      <h3>{state.error ? "Einladung nicht angenommen" : "Nehme Einladung an …"}</h3>
      {state.error && <><p>{state.error}</p><button className="btn" onClick={() => navigate("/", { replace: true })}>Zum Cockpit</button></>}
    </div>
  );
}
