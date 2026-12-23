
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { getSystemStatus } from "../services/api";
import { useAuth } from "../context/auth";

const pageTitles = {
  "/": "Dashboard",
  "/parking": "Parking Management",
  "/analytics": "Analytics",
  "/violations": "Violations",
  "/settings": "Settings",
};

function Topbar() {
  const location = useLocation();
  const { user } = useAuth();
  const title = pageTitles[location.pathname] || "Dashboard";

  const [status, setStatus] = useState({
    api: null,
    database: null,
  });

  useEffect(() => {
    let cancelled = false;

    getSystemStatus()
      .then((result) => {
        if (!cancelled) {
          setStatus({
            api: result.api,
            database: result.database,
          });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatus({ api: false, database: false });
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const allOk = status.api && status.database;

  return (
    <header className="topbar">
      <div>
        <h1>{title}</h1>
        <p>Welcome to the CarSpot Administration Portal</p>
      </div>

      <div className="topbar-right">
        <div className="system-status">
          <span
            className={`status-dot ${allOk ? "" : "offline"}`}
          ></span>
          {allOk
            ? "System Online"
            : status.api === null
              ? "Checking..."
              : "System Issues"}
        </div>

        <div className="topbar-avatar" aria-hidden="true">
          {user?.email?.charAt(0).toUpperCase() || "A"}
        </div>
      </div>
    </header>
  );
}

export default Topbar;
