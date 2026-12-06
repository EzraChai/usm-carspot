
import { useMemo, useState } from "react";
import "./Analytics.css";

const analyticsData = {
  "7days": {
    daily: [
      { day: "Mon", occupancy: 48 },
      { day: "Tue", occupancy: 55 },
      { day: "Wed", occupancy: 62 },
      { day: "Thu", occupancy: 58 },
      { day: "Fri", occupancy: 72 },
      { day: "Sat", occupancy: 42 },
      { day: "Sun", occupancy: 35 },
    ],
    average: 53,
    peak: 72,
    peakDay: "Friday",
  },
  "30days": {
    daily: [
      { day: "Week 1", occupancy: 45 },
      { day: "Week 2", occupancy: 57 },
      { day: "Week 3", occupancy: 63 },
      { day: "Week 4", occupancy: 59 },
    ],
    average: 56,
    peak: 78,
    peakDay: "Week 3",
  },
};

const hourlyData = [
  { hour: "7 AM", occupancy: 15 },
  { hour: "8 AM", occupancy: 32 },
  { hour: "9 AM", occupancy: 58 },
  { hour: "10 AM", occupancy: 72 },
  { hour: "11 AM", occupancy: 80 },
  { hour: "12 PM", occupancy: 68 },
  { hour: "1 PM", occupancy: 75 },
  { hour: "2 PM", occupancy: 85 },
  { hour: "3 PM", occupancy: 78 },
  { hour: "4 PM", occupancy: 62 },
  { hour: "5 PM", occupancy: 40 },
  { hour: "6 PM", occupancy: 20 },
];

const zoneData = [
  { name: "Engineering Zone A", occupied: 65, capacity: 80 },
  { name: "Engineering Zone B", occupied: 45, capacity: 70 },
  { name: "Main Zone A", occupied: 100, capacity: 120 },
  { name: "Residential Zone", occupied: 55, capacity: 100 },
];

function Analytics() {
  const [dateRange, setDateRange] = useState("7days");

  const selectedData = analyticsData[dateRange];

  const zoneStats = useMemo(() => {
    return zoneData.map((zone) => ({
      ...zone,
      percentage: Math.round((zone.occupied / zone.capacity) * 100),
    }));
  }, []);

  const chartPoints = hourlyData
    .map((item, index) => {
      const x = 40 + index * (520 / (hourlyData.length - 1));
      const y = 190 - (item.occupancy / 100) * 160;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <div className="analytics-page">
      <div className="analytics-header">
        <div>
          <h1>Analytics Dashboard</h1>
          <p>Monitor parking occupancy and utilization trends.</p>
        </div>

        <select
          value={dateRange}
          onChange={(e) => setDateRange(e.target.value)}
          className="date-filter"
        >
          <option value="7days">Last 7 Days</option>
          <option value="30days">Last 30 Days</option>
        </select>
      </div>

      {/* Summary Cards */}
      <div className="analytics-summary">
        <div className="analytics-card">
          <p>Average Occupancy</p>
          <h2>{selectedData.average}%</h2>
          <span>Average across the selected period</span>
        </div>

        <div className="analytics-card">
          <p>Peak Occupancy</p>
          <h2>{selectedData.peak}%</h2>
          <span>Highest recorded occupancy</span>
        </div>

        <div className="analytics-card">
          <p>Peak Period</p>
          <h2>{selectedData.peakDay}</h2>
          <span>Period with highest occupancy</span>
        </div>

        <div className="analytics-card">
          <p>Registered Bays</p>
          <h2>500</h2>
          <span>Demo registered parking spaces</span>
        </div>
      </div>

      {/* Hourly Occupancy Chart */}
      <div className="analytics-panel">
        <div className="panel-heading">
          <div>
            <h3>Hourly Occupancy Trend</h3>
            <p>Example occupancy throughout the day</p>
          </div>
          <span className="chart-unit">Occupancy (%)</span>
        </div>

        <div className="line-chart-container">
          <svg
            viewBox="0 0 580 230"
            className="line-chart"
            role="img"
            aria-label="Demo hourly parking occupancy line chart"
          >
            {[0, 25, 50, 75, 100].map((value) => {
              const y = 190 - (value / 100) * 160;

              return (
                <g key={value}>
                  <line
                    x1="40"
                    y1={y}
                    x2="560"
                    y2={y}
                    className="chart-grid-line"
                  />
                  <text x="30" y={y + 4} textAnchor="end">
                    {value}
                  </text>
                </g>
              );
            })}

            <polyline
              points={chartPoints}
              className="occupancy-line"
            />

            {hourlyData.map((item, index) => {
              const x = 40 + index * (520 / (hourlyData.length - 1));
              const y = 190 - (item.occupancy / 100) * 160;

              return (
                <g key={item.hour}>
                  <circle
                    cx={x}
                    cy={y}
                    r="4"
                    className="chart-point"
                  />
                  {index % 2 === 0 && (
                    <text
                      x={x}
                      y="215"
                      textAnchor="middle"
                    >
                      {item.hour}
                    </text>
                  )}
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      {/* Daily Trend and Occupancy Distribution */}
      <div className="analytics-grid">
        <div className="analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Daily Occupancy Trend</h3>
              <p>Average occupancy by day or week</p>
            </div>
          </div>

          <div className="bar-chart">
            {selectedData.daily.map((item) => (
              <div className="bar-item" key={item.day}>
                <div className="bar-value">{item.occupancy}%</div>
                <div className="bar-track">
                  <div
                    className="bar-fill"
                    style={{ height: `${item.occupancy}%` }}
                  />
                </div>
                <span>{item.day}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Occupancy Distribution</h3>
              <p>Overall parking space distribution</p>
            </div>
          </div>

          <div className="distribution-content">
            <div className="donut-chart">
              <div className="donut-center">
                <strong>63%</strong>
                <span>Occupied</span>
              </div>
            </div>

            <div className="distribution-legend">
              <div>
                <span className="legend-dot occupied-dot" />
                Occupied
                <strong>315</strong>
              </div>
              <div>
                <span className="legend-dot available-dot" />
                Available
                <strong>185</strong>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Zone Utilization */}
      <div className="analytics-panel zone-utilization">
        <div className="panel-heading">
          <div>
            <h3>Parking Zone Utilization</h3>
            <p>Occupied spaces compared with each zone's capacity</p>
          </div>
        </div>

        <div className="zone-chart">
          {zoneStats.map((zone) => (
            <div className="zone-chart-row" key={zone.name}>
              <div className="zone-chart-info">
                <strong>{zone.name}</strong>
                <span>
                  {zone.occupied} / {zone.capacity} bays ({zone.percentage}%)
                </span>
              </div>

              <div className="zone-progress-track">
                <div
                  className={`zone-progress-fill ${
                    zone.percentage >= 80 ? "high-occupancy" : ""
                  }`}
                  style={{ width: `${zone.percentage}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <p className="analytics-disclaimer">
        Demo analytics data only. Live analytics will be connected to the
        backend and YOLOv8 occupancy records in a later integration step.
      </p>
    </div>
  );
}

export default Analytics;
