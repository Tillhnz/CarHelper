import { NavLink, Link } from "react-router-dom";
import { useData } from "./feedback.jsx";
import { Icon } from "./ui.jsx";

const LINKS = [
  ["/", "Cockpit", "cockpit"],
  ["/vehicles", "Fahrzeuge", "car"],
  ["/log", "Logbuch", "log"],
  ["/stats", "Auswertung", "chart"],
];

export function BrandMark({ size = 26 }) {
  // Die Marke ist eine kleine Plakette: Monatskranz mit Zeiger
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="var(--blue)" />
      <circle cx="16" cy="16" r="10.5" fill="var(--bg)" />
      {Array.from({ length: 12 }, (_, k) => {
        const a = (k * 30 - 90) * (Math.PI / 180);
        return <line key={k} x1={16 + 7.6 * Math.cos(a)} y1={16 + 7.6 * Math.sin(a)} x2={16 + 9.2 * Math.cos(a)} y2={16 + 9.2 * Math.sin(a)}
          stroke="var(--ink)" strokeWidth={k ? 1 : 2} strokeLinecap="round" />;
      })}
      <line x1="16" y1="16" x2={16 + 5.5 * Math.cos(Math.PI / 3)} y2={16 + 5.5 * Math.sin(Math.PI / 3)} stroke="var(--due)" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="16" cy="16" r="1.6" fill="var(--ink)" />
    </svg>
  );
}

export default function Shell({ user, onLogout, children }) {
  const { capture } = useData();
  return (
    <div className="shell">
      <aside className="nav">
        <Link to="/" className="brand"><BrandMark />CarHelper</Link>
        <button className="btn primary capture-btn" onClick={() => capture()}>
          <Icon name="plus" size={18} /> Erfassen
        </button>
        <nav className="nav-links" aria-label="Hauptnavigation">
          {LINKS.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === "/"}><Icon name={icon} />{label}</NavLink>
          ))}
          <NavLink to="/settings"><Icon name="gear" />Einstellungen</NavLink>
        </nav>
        <div className="nav-foot">
          <span>{user.email}</span>
          <button className="link" onClick={onLogout}>Abmelden</button>
        </div>
      </aside>

      <header className="topbar">
        <Link to="/" className="brand"><BrandMark size={24} />CarHelper</Link>
        <NavLink to="/settings" className="btn ghost" aria-label="Einstellungen"><Icon name="gear" /></NavLink>
      </header>

      <main className="main" id="inhalt">{children}</main>

      <nav className="tabbar" aria-label="Hauptnavigation">
        {LINKS.slice(0, 2).map(([to, label, icon]) => (
          <NavLink key={to} to={to} end={to === "/"}><Icon name={icon} size={22} />{label}</NavLink>
        ))}
        <button className="tab-capture" onClick={() => capture()} aria-label="Erfassen">
          <span className="fab"><Icon name="plus" size={26} /></span>Erfassen
        </button>
        {LINKS.slice(2).map(([to, label, icon]) => (
          <NavLink key={to} to={to}><Icon name={icon} size={22} />{label}</NavLink>
        ))}
      </nav>
    </div>
  );
}
