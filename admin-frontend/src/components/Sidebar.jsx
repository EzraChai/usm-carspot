import { NavLink } from "react-router-dom";

const navigation = [
  { name: "Dashboard", path: "/", icon: "▦" },
  { name: "Parking Management", path: "/parking", icon: "🅿" },
  // { name: "Analytics", path: "/analytics", icon: "▥" },
  { name: "Violations", path: "/violations", icon: "⚠" },
  { name: "Settings", path: "/settings", icon: "⚙" },
];

function Sidebar() {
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
        <div className="admin-avatar">A</div>
        <div>
          <strong>Administrator</strong>
          <span>System Admin</span>
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
