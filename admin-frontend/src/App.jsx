
import { BrowserRouter, Routes, Route } from "react-router-dom";

import AdminLayout from "./layouts/AdminLayout";
import Dashboard from "./pages/Dashboard";
import ParkingManagement from "./pages/ParkingManagement";
import Analytics from "./pages/Analytics";
import Violations from "./pages/Violations";
import Settings from "./pages/Settings";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AdminLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="parking" element={<ParkingManagement />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="violations" element={<Violations />} />
          <Route path="settings" element={<Settings />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
