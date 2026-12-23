import { useState } from "react";
import { LogOut } from "lucide-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../context/auth";

const navigation = [
  { name: "Dashboard", path: "/", icon: "▦" },
  { name: "Parking Management", path: "/parking", icon: "🅿" },
  // { name: "Analytics", path: "/analytics", icon: "▥" },
  { name: "Violations", path: "/violations", icon: "⚠" },
  { name: "Settings", path: "/settings", icon: "⚙" },
];

function Sidebar() {
  const { user, signOut } = useAuth();
  const [logoutError, setLogoutError] = useState("");
  const [signingOut, setSigningOut] = useState(false);

  async function handleSignOut() {
    setLogoutError("");
    setSigningOut(true);

    try {
      await signOut();
    } catch {
      setLogoutError("Could not sign out. Check your connection and try again.");
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-icon">C</div>
        <div>
          <h2>CarSpot</h2>
          <span>Admin Portal</span>
        </div>
      </div>

      <div className="sidebar-section">
        <p className="sidebar-label">MAIN MENU</p>

        <nav className="sidebar-nav">
          {navigation.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.name}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="sidebar-footer">
        <div className="sidebar-account">
          <div className="admin-avatar">
            {user?.email?.charAt(0).toUpperCase() || "A"}
          </div>
          <div>
            <strong>{user?.email || "Administrator"}</strong>
            <span>System Admin</span>
          </div>
        </div>
        <button
          className="sidebar-logout"
          type="button"
          aria-label="Sign out"
          onClick={handleSignOut}
          disabled={signingOut}
        >
          <LogOut size={17} aria-hidden="true" />
          <span>{signingOut ? "Signing out…" : "Sign out"}</span>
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
