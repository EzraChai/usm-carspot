
import { useEffect, useState } from "react";
import {
  getOverview,
  getZoneAnalytics,
} from "../services/api";

import "./Dashboard.css";

function Dashboard() {
  const [overview, setOverview] = useState(null);
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadDashboard() {
      try {
        setLoading(true);
        setError("");

        const [overviewData, zoneData] = await Promise.all([
          getOverview(),
          getZoneAnalytics(),
        ]);

        setOverview(overviewData);
        setZones(zoneData);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();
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

  const parkingStats = [
    {
      title: "Total Spaces",
      value: overview.total_bays,
      description: "Registered active parking bays",
      icon: "P",
      color: "blue",
    },
    {
      title: "Available Spaces",
      value: overview.available_bays,
      description: "Currently available bays",
      icon: "A",
      color: "green",
    },
    {
      title: "Occupied Spaces",
      value: overview.occupied_bays,
      description: "Currently occupied bays",
      icon: "O",
      color: "orange",
    },
    {
      title: "Occupancy Rate",
      value: `${overview.occupancy_percentage}%`,
      description: "Overall parking occupancy",
      icon: "%",
      color: "purple",
    },
  ];

  const occupancy = overview.occupancy_percentage;

  return (
    <div className="dashboard">
      <div className="dashboard-heading">
        <div>
          <h2>Dashboard Overview</h2>
          <p>Monitor parking availability and campus activity.</p>
        </div>

        <span className="demo-label">LIVE DATABASE</span>
      </div>

      {/* Statistics Cards */}
      <div className="stats-grid">
        {parkingStats.map((stat) => (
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

      {/* Occupancy and Zone Overview */}
      <div className="dashboard-grid">
        <section className="dashboard-card occupancy-card">
          <div className="card-heading">
            <div>
              <h3>Parking Occupancy</h3>
              <p>Current overall parking status</p>
            </div>
          </div>

          <div className="occupancy-content">
            <div
              className="occupancy-circle"
              style={{
                background: `conic-gradient(#2563eb ${occupancy}%, #e2e8f0 ${occupancy}%)`,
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
                <strong>{overview.occupied_bays}</strong>
              </div>

              <div>
                <span className="legend-dot available-dot"></span>
                <span>Available</span>
                <strong>{overview.available_bays}</strong>
              </div>
            </div>
          </div>
        </section>

        {/* Zone Overview */}
        <section className="dashboard-card lots-card">
          <div className="card-heading">
            <div>
              <h3>Parking Zone Overview</h3>
              <p>Occupancy by parking zone</p>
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
      </div>

      <p className="analytics-disclaimer">
        Occupancy information is retrieved from the USM CarSpot database.
      </p>
    </div>
  );
}

export default Dashboard;
