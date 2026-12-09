import { useState } from "react";
import { api } from "../api.js";
import { Loading, toast, useLoad } from "../components/feedback.jsx";
import { Field, Segmented, Status } from "../components/ui.jsx";
import { fmtDate } from "../format.js";

/** Link anzeigen und kopieren. Er erscheint nur einmal, der Server speichert ihn nicht. */
export function CopyLink({ link, text }) {
  const copy = async () => {
    try { await navigator.clipboard.writeText(link); toast("Link kopiert"); }
    catch { toast("Kopieren ging nicht. Bitte markieren und kopieren.", { error: true }); }
  };
  return (
    <div className="copy-link">
      {text && <p className="small" style={{ margin: "0 0 0.5rem" }}>{text}</p>}
      <div className="copy-row">
        <input readOnly value={link} onFocus={(e) => e.target.select()} aria-label="Link" />
        <button type="button" className="btn primary" onClick={copy}>Kopieren</button>
        {navigator.share && <button type="button" className="btn" onClick={() => navigator.share({ title: "CarHelper", url: link }).catch(() => {})}>Teilen</button>}
      </div>
      <p className="muted small" style={{ margin: "0.4rem 0 0" }}>Der Link wird nur jetzt angezeigt.</p>
    </div>
  );
}

export default function Users() {
  const { data, error, reload } = useLoad(() => Promise.all([api.get("/admin/users"), api.get("/admin/invites"), api.get("/vehicles")]), []);
  const [link, setLink] = useState(null);
  const [inv, setInv] = useState({ note: "", vehicle_id: "", share_role: "edit", days: "7" });
  if (!data) return <Loading error={error} />;
  const [users, invites, vehicles] = data;
  const own = vehicles.filter((v) => v.access === "owner" && !v.sold);

  const act = async (fn, ok) => {
    try { await fn(); if (ok) toast(ok); reload(); } catch (err) { toast(err.message, { error: true }); }
  };
  const resetLink = async (u) => {
    try {
      const r = await api.post(`/admin/users/${u.id}/reset`);
      setLink({ link: r.link, text: `Passwort-Link für ${u.email}. Gültig ${r.hours} Stunden, nur einmal. Ein älterer Link verfällt.` });
    } catch (err) { toast(err.message, { error: true }); }
  };
  const createInvite = async (e) => {
    e.preventDefault();
    try {
      const r = await api.post("/admin/invites", { note: inv.note.trim() || null, vehicle_id: inv.vehicle_id ? Number(inv.vehicle_id) : null,
        share_role: inv.share_role, days: Number(inv.days) || 7 });
      const v = own.find((x) => String(x.id) === inv.vehicle_id);
      setLink({ link: r.link, text: `Einladung${inv.note ? ` für ${inv.note}` : ""}. Wer den Link öffnet, legt ein Konto an${v ? ` und hat ${v.name} sofort in der Liste` : ""}. Gültig ${inv.days} Tage, nur einmal.` });
      setInv({ ...inv, note: "" });
      reload();
    } catch (err) { toast(err.message, { error: true }); }
  };
  const open = invites.filter((i) => !i.used && !i.expired);

  return (
    <div style={{ maxWidth: 860 }}>
      <div className="page-head"><div><h1>Nutzer</h1><p>Konten auf diesem Server. Jedes Konto hat eigene Fahrzeuge; geteilte Fahrzeuge verwaltest du am Fahrzeug unter „Daten“.</p></div></div>

      {link && <section className="panel"><CopyLink link={link.link} text={link.text} /></section>}

      <ul className="rows" style={{ marginBottom: "var(--gap)" }}>
        {users.map((u) => (
          <li key={u.id} className="user-row">
            <span className="main-col">
              <span className="title">{u.name || u.email}{u.me ? " (du)" : ""}</span>
              <span className="sub" style={{ display: "block" }}>
                {[u.name ? u.email : null, `seit ${fmtDate(u.created)}`, `${u.vehicles} ${u.vehicles === 1 ? "Fahrzeug" : "Fahrzeuge"}`,
                  u.shared ? `nutzt ${u.shared} geteilte${u.shared === 1 ? "s" : ""}` : null].filter(Boolean).join(" · ")}
              </span>
            </span>
            <span className="user-tags">
              {u.role === "admin" && <Status status="ok" label="Admin" />}
              {!u.active && <Status status="due" label="Gesperrt" />}
            </span>
            {!u.me && (
              <span className="member-actions">
                <button className="btn small" onClick={() => resetLink(u)}>Passwort-Link</button>
                <button className="btn small ghost" onClick={() => act(() => api.put(`/admin/users/${u.id}`, { active: !u.active }), u.active ? `${u.email} gesperrt` : `${u.email} entsperrt`)}>
                  {u.active ? "Sperren" : "Entsperren"}</button>
                <button className="btn small ghost" onClick={() => act(() => api.put(`/admin/users/${u.id}`, { role: u.role === "admin" ? "user" : "admin" }))}>
                  {u.role === "admin" ? "Kein Admin" : "Zum Admin"}</button>
                <button className="btn small ghost danger" onClick={() => {
                  if (window.prompt(`Konto ${u.email} mit ${u.vehicles} eigenen Fahrzeugen und allen Einträgen löschen? Zum Bestätigen die E-Mail eintippen.`) === u.email)
                    act(() => api.del(`/admin/users/${u.id}`), "Konto gelöscht");
                }}>Löschen</button>
              </span>
            )}
          </li>
        ))}
      </ul>

      <section className="panel">
        <h2 style={{ marginBottom: "0.3rem" }}>Einladen</h2>
        <p className="muted small" style={{ marginTop: 0 }}>Ein Einladungslink erlaubt genau ein neues Konto, auch wenn die Registrierung gesperrt ist. Optional teilt er gleich ein Fahrzeug.</p>
        <form onSubmit={createInvite} className="grid-2">
          <Field label="Für wen" hint="nur zur Erinnerung"><input value={inv.note} onChange={(e) => setInv({ ...inv, note: e.target.value })} placeholder="z. B. Maike" /></Field>
          <Field label="Gültig">
            <select value={inv.days} onChange={(e) => setInv({ ...inv, days: e.target.value })}>
              <option value="1">1 Tag</option><option value="7">7 Tage</option><option value="30">30 Tage</option>
            </select>
          </Field>
          <Field label="Fahrzeug teilen">
            <select value={inv.vehicle_id} onChange={(e) => setInv({ ...inv, vehicle_id: e.target.value })}>
              <option value="">Keins</option>
              {own.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
            </select>
          </Field>
          {inv.vehicle_id && (
            <div className="field">
              <span className="field-label">Rechte</span>
              <Segmented label="Rechte" value={inv.share_role} onChange={(r) => setInv({ ...inv, share_role: r })} options={[["edit", "Darf eintragen"], ["view", "Nur ansehen"]]} />
            </div>
          )}
          <div className="span-all"><button className="btn primary">Einladungslink erstellen</button></div>
        </form>
        {invites.length > 0 && (
          <ul className="rows" style={{ marginTop: "1rem" }}>
            {invites.slice(0, 12).map((i) => (
              <li key={i.id} className="user-row">
                <span className="main-col">
                  <span className="title">{i.note || "Einladung"}{i.vehicle ? ` · ${i.vehicle}` : ""}</span>
                  <span className="sub" style={{ display: "block" }}>
                    {i.used ? `angenommen von ${i.used_by ?? "gelöschtem Konto"} am ${fmtDate(i.used)}` : i.expired ? "abgelaufen" : `gültig bis ${fmtDate(i.expires)}`}
                  </span>
                </span>
                <span />
                {!i.used && <span className="member-actions"><button className="btn small ghost" onClick={() => act(() => api.del(`/admin/invites/${i.id}`), "Einladung zurückgezogen")}>
                  {i.expired ? "Entfernen" : "Zurückziehen"}</button></span>}
              </li>
            ))}
          </ul>
        )}
        {open.length === 0 && invites.length > 0 && <p className="muted small">Keine offenen Einladungen.</p>}
      </section>
    </div>
  );
}
