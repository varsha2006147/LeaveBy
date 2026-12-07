import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { TabBar } from "./components";
import CheckIn from "./screens/CheckIn";
import Rides from "./screens/Rides";
import Routines from "./screens/Routines";
import Setup from "./screens/Setup";
import Today from "./screens/Today";
import Welcome from "./screens/Welcome";
import { AppProvider, useApp } from "./state";

function Shell() {
  const { user, routines } = useApp();
  const { pathname } = useLocation();

  if (!user && pathname !== "/welcome") return <Navigate to="/welcome" replace />;
  // First run: no routine yet, so set one up before anything else.
  if (user && routines?.length === 0 && pathname === "/") return <Navigate to="/setup" replace />;
  const showTabs = user && !["/welcome", "/setup"].includes(pathname);

  return (
    <>
      <Routes>
        <Route path="/welcome" element={user ? <Navigate to="/" replace /> : <Welcome />} />
        <Route path="/setup" element={<Setup />} />
        <Route path="/" element={<Today />} />
        <Route path="/routines" element={<Routines />} />
        <Route path="/rides" element={<Rides />} />
        <Route path="/checkin" element={<CheckIn />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      {showTabs && <TabBar />}
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Shell />
      </AppProvider>
    </BrowserRouter>
  );
}
