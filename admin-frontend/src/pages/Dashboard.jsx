import "./Dashboard.css";

const parkingStats = [
  {
    title: "Total Spaces",
    value: "500",
    description: "Registered parking spaces",
    icon: "🅿",
    color: "blue",
  },
  {
    title: "Available Spaces",
    value: "185",
    description: "Spaces currently available",
    icon: "✓",
    color: "green",
  },
  {
    title: "Occupied Spaces",
    value: "315",
    description: "Spaces currently occupied",
    icon: "🚗",
    color: "orange",
  },
  {
    title: "Occupancy Rate",
    value: "63%",
    description: "Overall parking occupancy",
    icon: "▥",
    color: "purple",
  },
];

const parkingLots = [
  {
    name: "Engineering Campus",
    total: 150,
    occupied: 110,
  },
  {
    name: "Main Campus",
    total: 200,
    occupied: 125,
  },
  {
    name: "Residential Area",
    total: 100,
    occupied: 55,
  },
  {
    name: "Sports Complex",
    total: 50,
    occupied: 25,
  },
];

const recentActivities = [
  {
    vehicle: "ABC 1234",
    location: "Engineering Campus",
    action: "Entered",
    time: "09:15 AM",
  },
  {
    vehicle: "PEN 5678",
    location: "Main Campus",
    action: "Exited",
    time: "09:10 AM",
  },
  {
    vehicle: "JQW 9012",
    location: "Residential Area",
    action: "Entered",
    time: "09:05 AM",
  },
  {
    vehicle: "KLM 3456",
    location: "Sports Complex",
    action: "Entered",
    time: "08:55 AM",
  },
];

function Dashboard() {
  return (
    <div className="dashboard">

      {/* Page Heading */}
      <div className="dashboard-heading">
        <div>
          <h2>Dashboard Overview</h2>
          <p>Monitor parking availability and campus activity.</p>
        </div>

        <span className="demo-label">DEMO DATA</span>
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

      {/* Parking Overview */}
      <div className="dashboard-grid">

        <section className="dashboard-card occupancy-card">
          <div className="card-heading">
            <div>
              <h3>Parking Occupancy</h3>
              <p>Overall campus parking status</p>
            </div>
          </div>

          <div className="occupancy-content">
            <div
              className="occupancy-circle"
              style={{
                background: "conic-gradient(#2563eb 63%, #e2e8f0 63%)",
              }}
            >
              <div className="occupancy-inner">
                <h2>63%</h2>
                <span>Occupied</span>
              </div>
            </div>

            <div className="occupancy-legend">
              <div>
                <span className="legend-dot occupied-dot"></span>
                <span>Occupied</span>
                <strong>315</strong>
              </div>

              <div>
                <span className="legend-dot available-dot"></span>
                <span>Available</span>
                <strong>185</strong>
              </div>
            </div>
          </div>
        </section>

        {/* Parking Lots */}
        <section className="dashboard-card lots-card">
          <div className="card-heading">
            <div>
              <h3>Parking Lot Overview</h3>
              <p>Occupancy by parking location</p>
            </div>
          </div>

          <div className="parking-lots">
            {parkingLots.map((lot) => {
              const percentage = Math.round(
                (lot.occupied / lot.total) * 100
              );

              return (
                <div className="lot-item" key={lot.name}>
                  <div className="lot-info">
                    <strong>{lot.name}</strong>
                    <span>
                      {lot.occupied}/{lot.total} occupied
                    </span>
                  </div>

                  <div className="progress-track">
                    <div
                      className="progress-fill"
                      style={{ width: `${percentage}%` }}
                    ></div>
                  </div>

                  <span className="lot-percentage">
                    {percentage}%
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      {/* Recent Activity */}
      <section className="dashboard-card activity-card">
        <div className="card-heading">
          <div>
            <h3>Recent Parking Activity</h3>
            <p>Latest vehicle entry and exit records</p>
          </div>
        </div>

        <div className="table-wrapper">
          <table className="activity-table">
            <thead>
              <tr>
                <th>Vehicle Number</th>
                <th>Parking Location</th>
                <th>Activity</th>
                <th>Time</th>
              </tr>
            </thead>

            <tbody>
              {recentActivities.map((activity, index) => (
                <tr key={index}>
                  <td>{activity.vehicle}</td>
                  <td>{activity.location}</td>
                  <td>
                    <span
                      className={`activity-badge ${
                        activity.action === "Entered"
                          ? "entered"
                          : "exited"
                      }`}
                    >
                      {activity.action}
                    </span>
                  </td>
                  <td>{activity.time}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

    </div>
  );
}

export default Dashboard;
