import { useCallback, useEffect, useMemo, useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { api, clearToken, getToken, setUnauthorizedHandler } from "./api.js";
import Capture from "./components/Capture.jsx";
import { DataContext, ErrorBoundary, ToastHost } from "./components/feedback.jsx";
import Shell from "./components/Shell.jsx";
import Cockpit from "./pages/Cockpit.jsx";
import Login, { AcceptInvite } from "./pages/Login.jsx";
import Users from "./pages/Users.jsx";
import Inbox from "./pages/Inbox.jsx";
import Logbook from "./pages/Logbook.jsx";
import Settings from "./pages/Settings.jsx";
import Stats from "./pages/Stats.jsx";
import VehicleDetail from "./pages/VehicleDetail.jsx";
import VehicleFile from "./pages/VehicleFile.jsx";
import Vehicles, { NewVehicle } from "./pages/Vehicles.jsx";

export default function App() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!getToken());
  const [version, setVersion] = useState(0);
  const [captureState, setCaptureState] = useState(null);

  const logout = useCallback(() => {
    clearToken();
    setUser(null);
    navigate("/login");
  }, [navigate]);

  const loadUser = useCallback(async () => {
    try {
      setUser(await api.get("/me"));
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => { setUser(null); navigate("/login"); });
    if (getToken()) loadUser();
  }, [loadUser, navigate]);

  const data = useMemo(() => ({
    version,
    bump: () => setVersion((v) => v + 1),
    capture: (kind = "fuel", opts = {}) => setCaptureState({ kind, ...opts }),
  }), [version]);

  if (loading) return <div className="main muted">Lade …</div>;

  if (!user) {
    return (
      <>
        <ToastHost />
        <Routes>
          <Route path="/login" element={<Login onLoggedIn={loadUser} />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </>
    );
  }

  return (
    <DataContext.Provider value={data}>
      <ToastHost />
      <Shell isAdmin={user.is_admin}>
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<Cockpit />} />
            <Route path="/vehicles" element={<Vehicles />} />
            <Route path="/vehicles/new" element={<NewVehicle />} />
            <Route path="/vehicles/:id/akte" element={<VehicleFile />} />
            <Route path="/vehicles/:id/:tab?" element={<VehicleDetail />} />
            <Route path="/log" element={<Logbook />} />
            <Route path="/inbox" element={<Inbox />} />
            <Route path="/stats" element={<Stats />} />
            <Route path="/settings" element={<Settings user={user} onChange={setUser} onLogout={logout} />} />
            <Route path="/login" element={<AcceptInvite />} />
            {user.is_admin && <Route path="/users" element={<Users />} />}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ErrorBoundary>
      </Shell>
      {captureState && (
        <Capture {...captureState} onClose={() => setCaptureState(null)}
          onSaved={() => { setVersion((v) => v + 1); captureState.onSaved?.(); }} />
      )}
    </DataContext.Provider>
  );
}
