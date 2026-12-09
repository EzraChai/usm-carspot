
import { useEffect, useState } from "react";
import {
  getOverview,
  getZoneAnalytics,
  getLiveOccupancy,
} from "../services/api";

import "./Dashboard.css";

function formatTime(value) {
  if (!value) return "-";

  return new Date(value).toLocaleString();
}

function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [zones, setZones] = useState([]);
  const [live, setLive] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadDashboard() {
      try {
        setError("");

        const [overviewData, zoneData, liveData] = await Promise.all([
          getOverview(),
          getZoneAnalytics(),
          getLiveOccupancy(),
        ]);

        setOverview(overviewData);
        setZones(zoneData);
        setLive(liveData);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();

    // Keep live occupancy current while the dashboard is open.
    const interval = setInterval(async () => {
      try {
        setLive(await getLiveOccupancy());
      } catch {
        // Keep showing the last successful snapshot.
      }
    }, 30000);

    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return <div className="dashboard">Loading dashboard...</div>;
  }

  if (error) {
    return (
      <div className="dashboard">
        <h2>Dashboard</h2>
        <p style={{ color: "red" }}>
          Unable to load dashboard: {error}
        </p>
      </div>
    );
  }

  const liveStats = [
    {
      title: "Total Parking Spaces",
      value: live.total_spaces,
      description: "Bays registered across all parking places",
      icon: "P",
      color: "blue",
    },
    {
      title: "Occupied Spaces",
      value: live.occupied_bays,
      description: "Currently occupied (live detection)",
      icon: "O",
      color: "orange",
    },
    {
      title: "Available Spaces",
      value: live.empty_bays,
      description: "Currently available (live detection)",
      icon: "A",
      color: "green",
    },
    {
      title: "Live Occupancy Rate",
      value: `${live.occupancy_percentage}%`,
      description: "Overall live parking occupancy",
      icon: "%",
      color: "purple",
    },
  ];

  const registeredStats = [
    {
      title: "Registered Bays",
      value: overview.total_bays,
      description: "Active bays in the admin registry",
    },
    {
      title: "Registered Available",
      value: overview.available_bays,
      description: "Available bays in the admin registry",
    },
  ];

  const occupancy = live.occupancy_percentage;

  return (
    <div className="dashboard">
      <div className="dashboard-heading">
        <div>
          <h2>Dashboard Overview</h2>
          <p>Monitor parking availability and campus activity.</p>
        </div>

        <div className="heading-badges">
          <span className="live-label">LIVE DETECTION</span>
          <span className="demo-label">LIVE DATABASE</span>
        </div>
      </div>

      {/* Live Statistics Cards */}
      <div className="stats-grid">
        {liveStats.map((stat) => (
          <div className="stat-card" key={stat.title}>
            <div className={`stat-icon ${stat.color}`}>
              {stat.icon}
            </div>

            <div className="stat-info">
              <p>{stat.title}</p>
              <h3>{stat.value}</h3>
              <span>{stat.description}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Live Occupancy and Parking Places */}
      <div className="dashboard-grid">
        <section className="dashboard-card occupancy-card">
          <div className="card-heading">
            <div>
              <h3>Live Parking Occupancy</h3>
              <p>
                Current status from the detection pipeline
                {live.last_updated
                  ? ` — updated ${formatTime(live.last_updated)}`
                  : ""}
              </p>
            </div>
          </div>

          <div className="occupancy-content">
            <div
              className="occupancy-circle"
              style={{
                background: `conic-gradient(#0B6E4F ${occupancy}%, #e5e9e3 ${occupancy}%)`,
              }}
            >
              <div className="occupancy-inner">
                <h2>{occupancy}%</h2>
                <span>Occupied</span>
              </div>
            </div>

            <div className="occupancy-legend">
              <div>
                <span className="legend-dot occupied-dot"></span>
                <span>Occupied</span>
                <strong>{live.occupied_bays}</strong>
              </div>

              <div>
                <span className="legend-dot available-dot"></span>
                <span>Available</span>
                <strong>{live.empty_bays}</strong>
              </div>

              {live.unknown_bays > 0 && (
                <div>
                  <span className="legend-dot unknown-dot"></span>
                  <span>Unknown</span>
                  <strong>{live.unknown_bays}</strong>
                </div>
              )}
            </div>
          </div>
        </section>

        {/* Parking Places (live) */}
        <section className="dashboard-card lots-card">
          <div className="card-heading">
            <div>
              <h3>Parking Places</h3>
              <p>Live occupancy by parking place</p>
            </div>
          </div>

          <div className="parking-lots">
            {live.places.map((place) => (
              <div className="lot-item" key={place.location_id}>
                <div className="lot-info">
                  <strong>{place.name}</strong>
                  <span>
                    {place.occupied_bays}/{place.total_bays} occupied
                    {place.unknown_bays > 0
                      ? ` · ${place.unknown_bays} unknown`
                      : ""}
                    {" · updated "}
                    {formatTime(place.last_updated)}
                  </span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${place.occupancy_percentage}%`,
                    }}
                  ></div>
                </div>

                <span className="lot-percentage">
                  {place.occupancy_percentage}%
                </span>
              </div>
            ))}

            {live.places.length === 0 && (
              <p>No parking places are currently reporting occupancy.</p>
            )}
          </div>
        </section>
      </div>

      {/* Admin Registry Zones */}
      <div className="dashboard-grid">
        <section className="dashboard-card lots-card">
          <div className="card-heading">
            <div>
              <h3>Parking Zone Overview</h3>
              <p>Occupancy by admin-registered zone</p>
            </div>
          </div>

          <div className="parking-lots">
            {zones.map((zone) => (
              <div className="lot-item" key={zone.zone_id}>
                <div className="lot-info">
                  <strong>{zone.zone_name}</strong>
                  <span>
                    {zone.occupied_bays}/{zone.total_bays} occupied
                  </span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${zone.occupancy_percentage}%`,
                    }}
                  ></div>
                </div>

                <span className="lot-percentage">
                  {zone.occupancy_percentage}%
                </span>
              </div>
            ))}

            {zones.length === 0 && (
              <p>No active parking zones found.</p>
            )}
          </div>
        </section>

        <section className="dashboard-card registry-card">
          <div className="card-heading">
            <div>
              <h3>Admin Registry</h3>
              <p>Registered bays managed in the admin portal</p>
            </div>
          </div>

          <div className="registry-stats">
            {registeredStats.map((stat) => (
              <div className="registry-stat" key={stat.title}>
                <span>{stat.title}</span>
                <strong>{stat.value}</strong>
                <small>{stat.description}</small>
              </div>
            ))}
          </div>
        </section>
      </div>

      <p className="analytics-disclaimer">
        Live occupancy is measured by the USM CarSpot detection pipeline and
        refreshed every 30 seconds. Zone figures come from the admin
        registry in the USM CarSpot database.
      </p>
    </div>
  );
}

export default Dashboard;
