import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { toast, useData, useLoad } from "./feedback.jsx";
import { Field, Segmented } from "./ui.jsx";
import { CopyLink } from "../pages/Users.jsx";

export const ROLE = { owner: "Besitzer", edit: "Darf eintragen", view: "Nur ansehen" };

/** Wer das Fahrzeug nutzt. Besitzer teilen und entziehen, andere können ein geteiltes Fahrzeug verlassen. */
export default function SharePanel({ v }) {
  const navigate = useNavigate();
  const { bump } = useData();
  const { data, reload } = useLoad(() => api.get(`/vehicles/${v.id}/members`), [v.id]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("edit");
  const [me, setMe] = useState(null);
  const [link, setLink] = useState(null);
  useEffect(() => { api.get("/me").then(setMe).catch(() => {}); }, []);
  if (!data) return null;
  const owner = data.my_role === "owner";

  const add = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/vehicles/${v.id}/shares`, { email: email.trim(), role });
      toast(`${v.name} geteilt`, { detail: email.trim() });
      setEmail("");
      reload();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const change = async (m, r) => {
    try { await api.put(`/vehicles/${v.id}/shares/${m.id}`, { role: r }); reload(); } catch (err) { toast(err.message, { error: true }); }
  };
  const remove = async (m) => {
    const leaving = m.me;
    if (!window.confirm(leaving ? `${v.name} aus deiner Liste entfernen? Die Einträge bleiben beim Besitzer.` : `${m.name} hat danach keinen Zugriff mehr auf ${v.name}.`)) return;
    try {
      await api.del(`/vehicles/${v.id}/shares/${m.id}`);
      bump();
      if (leaving) navigate("/vehicles"); else reload();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const invite = async () => {
    try {
      const r = await api.post("/admin/invites", { vehicle_id: v.id, share_role: role, note: `für ${v.name}` });
      setLink(r.link);
    } catch (err) { toast(err.message, { error: true }); }
  };

  return (
    <section className="panel" style={{ maxWidth: 760 }}>
      <h2 style={{ marginBottom: "0.3rem" }}>Geteilt mit</h2>
      <p className="muted small" style={{ marginTop: 0 }}>
        {owner ? "Andere Konten sehen das Fahrzeug in ihrer Liste. Mit „Darf eintragen“ erfassen sie Tankungen, Werkstatt und Fahrten; löschen, teilen und den OBD-Adapter verwalten kannst nur du."
          : `${data.members[0].name} hat ${v.name} mit dir geteilt.`}
      </p>
      <ul className="rows">
        {data.members.map((m) => (
          <li key={`${m.role}-${m.user_id}`} className="member-row">
            <span className="main-col">
              <span className="title">{m.name}{m.me ? " (du)" : ""}</span>
              <span className="sub" style={{ display: "block" }}>{m.email}</span>
            </span>
            {owner && m.role !== "owner" ? (
              <span className="member-actions">
                <select aria-label={`Rolle von ${m.name}`} value={m.role} onChange={(e) => change(m, e.target.value)} style={{ width: "auto" }}>
                  <option value="edit">{ROLE.edit}</option><option value="view">{ROLE.view}</option>
                </select>
                <button className="btn small ghost" onClick={() => remove(m)}>Entfernen</button>
              </span>
            ) : (
              <span className="member-actions">
                <span className="muted small">{ROLE[m.role]}</span>
                {m.me && m.role !== "owner" && <button className="btn small ghost" onClick={() => remove(m)}>Verlassen</button>}
              </span>
            )}
          </li>
        ))}
      </ul>
      {owner && (
        <form onSubmit={add} className="share-add">
          <Field label="E-Mail des Kontos"><input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@beispiel.de" /></Field>
          <div className="field">
            <span className="field-label">Rechte</span>
            <Segmented label="Rechte" value={role} onChange={setRole} options={[["edit", ROLE.edit], ["view", ROLE.view]]} />
          </div>
          <div className="actions" style={{ marginTop: 0, alignSelf: "end" }}>
            <button className="btn primary">Teilen</button>
            {me?.is_admin && <button type="button" className="btn" onClick={invite}>Noch kein Konto? Einladungslink</button>}
          </div>
        </form>
      )}
      {link && <CopyLink link={link} text={`Schick diesen Link. Wer ihn öffnet, legt ein Konto an und hat ${v.name} sofort in der Liste. Gültig 7 Tage, nur einmal.`} />}
    </section>
  );
}
