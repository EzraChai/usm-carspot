
import { useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "../components/Sidebar";
import Topbar from "../components/Topbar";

function AdminLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(
    () => window.matchMedia("(max-width: 768px)").matches,
  );

  useEffect(() => {
    const mobileViewport = window.matchMedia("(max-width: 768px)");
    const updateSidebarForViewport = () =>
      setSidebarCollapsed(mobileViewport.matches);

    mobileViewport.addEventListener("change", updateSidebarForViewport);
    return () =>
      mobileViewport.removeEventListener("change", updateSidebarForViewport);
  }, []);

  return (
    <div className={`admin-layout ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed((collapsed) => !collapsed)}
      />

      <main className="main-content">
        <Topbar />

        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

export default AdminLayout;
