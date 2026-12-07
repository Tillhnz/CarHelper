import { Link, NavLink } from "react-router-dom";
import { useData } from "./feedback.jsx";
import { Icon } from "./ui.jsx";

const LINKS = [
  ["/", "Cockpit", "cockpit"],
  ["/vehicles", "Fahrzeuge", "car"],
  ["/log", "Logbuch", "log"],
  ["/stats", "Auswertung", "chart"],
];

export function Brand() {
  return <Link to="/" className="brand"><i aria-hidden="true" />CarHelper</Link>;
}

export default function Shell({ children }) {
  const { capture } = useData();
  return (
    <div className="shell">
      <header className="topnav">
        <Brand />
        <nav className="pillnav" aria-label="Hauptnavigation">
          {LINKS.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"}>{label}</NavLink>)}
        </nav>
        <div className="right">
          <NavLink to="/settings" className="iconbtn" aria-label="Einstellungen"><Icon name="gear" /></NavLink>
          <button className="btn primary capture-btn" onClick={() => capture()}><Icon name="plus" size={18} /> Erfassen</button>
        </div>
      </header>

      <main className="main" id="inhalt">{children}</main>

      <nav className="tabbar" aria-label="Hauptnavigation">
        {LINKS.slice(0, 2).map(([to, label, icon]) => (
          <NavLink key={to} to={to} end={to === "/"}><Icon name={icon} size={22} />{label}</NavLink>
        ))}
        <button className="tab-capture" onClick={() => capture()} aria-label="Erfassen">
          <span className="fab"><Icon name="plus" size={26} /></span>
        </button>
        {LINKS.slice(2).map(([to, label, icon]) => (
          <NavLink key={to} to={to}><Icon name={icon} size={22} />{label}</NavLink>
        ))}
      </nav>
    </div>
  );
}
