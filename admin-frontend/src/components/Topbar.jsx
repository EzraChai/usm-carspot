
import { useLocation } from "react-router-dom";

const pageTitles = {
  "/": "Dashboard",
  "/parking": "Parking Management",
  "/analytics": "Analytics",
  "/violations": "Violations",
  "/settings": "Settings",
};

function Topbar() {
  const location = useLocation();
  const title = pageTitles[location.pathname] || "Dashboard";

  return (
    <header className="topbar">
      <div>
        <h1>{title}</h1>
        <p>Welcome to the CarSpot Administration Portal</p>
      </div>

      <div className="topbar-right">
        <div className="system-status">
          <span className="status-dot"></span>
          System Online
        </div>

        <div className="topbar-avatar">A</div>
      </div>
    </header>
  );
}

export default Topbar;
