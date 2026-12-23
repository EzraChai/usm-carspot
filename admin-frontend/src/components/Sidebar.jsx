import { useState } from "react";
import {
  CarFront,
  LayoutDashboard,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  TriangleAlert,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../context/auth";

const navigation = [
  { name: "Dashboard", path: "/", icon: LayoutDashboard },
  { name: "Parking Management", path: "/parking", icon: CarFront },
  { name: "Violations", path: "/violations", icon: TriangleAlert },
  { name: "Settings", path: "/settings", icon: Settings },
];

function Sidebar({ collapsed, onToggle }) {
  const { user, signOut } = useAuth();
  const [logoutError, setLogoutError] = useState("");
  const [signingOut, setSigningOut] = useState(false);

  async function handleSignOut() {
    setLogoutError("");
    setSigningOut(true);

    try {
      await signOut();
    } catch {
      if (collapsed) onToggle();
      setLogoutError("Could not sign out. Check your connection and try again.");
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <aside className="sidebar" aria-label="Admin sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">C</div>
        <div className="sidebar-brand-copy">
          <h2>CarSpot</h2>
          <span>Admin Portal</span>
        </div>
        <button
          className="sidebar-collapse"
          type="button"
          onClick={onToggle}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!collapsed}
          aria-controls="admin-sidebar-navigation"
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? (
            <PanelLeftOpen size={18} aria-hidden="true" />
          ) : (
            <PanelLeftClose size={18} aria-hidden="true" />
          )}
        </button>
      </div>

      <div className="sidebar-section">
        <p className="sidebar-label">Main menu</p>

        <nav className="sidebar-nav" id="admin-sidebar-navigation" aria-label="Admin">
          {navigation.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              aria-label={item.name}
              title={collapsed ? item.name : undefined}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              <item.icon className="nav-icon" size={18} aria-hidden="true" />
              <span className="nav-label">{item.name}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="sidebar-footer">
        <div className="sidebar-account">
          <div className="admin-avatar">
            {user?.email?.charAt(0).toUpperCase() || "A"}
          </div>
          <div className="sidebar-account-copy">
            <strong>{user?.email || "Administrator"}</strong>
            <span>System Admin</span>
          </div>
        </div>
        <button
          className="sidebar-logout"
          type="button"
          aria-label="Sign out"
          title={collapsed ? "Sign out" : undefined}
          onClick={handleSignOut}
          disabled={signingOut}
        >
          <LogOut size={17} aria-hidden="true" />
          <span className="sidebar-logout-label">
            {signingOut ? "Signing out…" : "Sign out"}
          </span>
        </button>
        {logoutError && (
          <p className="sidebar-auth-error" role="alert">
            {logoutError}
          </p>
        )}
      </div>
    </aside>
  );
}

export default Sidebar;
