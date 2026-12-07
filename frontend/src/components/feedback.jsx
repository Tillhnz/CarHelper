import { Component, createContext, useContext, useEffect, useState } from "react";

// ---------- Meldungen ----------

let push = () => {};
export function toast(title, opts = {}) {
  push({ id: Math.random(), title, ...opts });
}

export function ToastHost() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    push = (t) => {
      setItems((old) => [...old.slice(-2), t]);
      setTimeout(() => setItems((old) => old.filter((x) => x.id !== t.id)), t.error ? 7000 : 4500);
    };
    return () => { push = () => {}; };
  }, []);
  return (
    <div className="toast-host" role="status" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={`toast${t.error ? " error" : ""}`}>
          <strong>{t.title}</strong>
          {t.detail && <span>{t.detail}</span>}
        </div>
      ))}
    </div>
  );
}

// ---------- Datenstand: nach jedem Erfassen laden Seiten neu ----------

export const DataContext = createContext({ version: 0, bump: () => {}, capture: () => {} });
export const useData = () => useContext(DataContext);

// ---------- Fehlergrenze ----------

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  render() {
    if (this.state.error) {
      return (
        <div className="empty">
          <h3>Diese Seite ließ sich nicht anzeigen</h3>
          <p>{String(this.state.error.message || this.state.error)}</p>
          <button className="btn" onClick={() => location.reload()}>Neu laden</button>
        </div>
      );
    }
    return this.props.children;
  }
}

/** Lädt Daten und lädt neu, wenn sich der Datenstand ändert. */
export function useLoad(fn, deps = []) {
  const { version } = useData();
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true }));
    fn().then(
      (data) => alive && setState({ data, error: null, loading: false }),
      (error) => alive && setState({ data: null, error, loading: false }),
    );
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, tick, ...deps]);
  return { ...state, reload: () => setTick((t) => t + 1) };
}

export function Loading({ error }) {
  if (error) return <div className="empty"><h3>Laden fehlgeschlagen</h3><p>{error.message}</p></div>;
  return <p className="muted" aria-busy="true">Lade …</p>;
}
