
import { useEffect, useMemo, useState } from "react";
import {
  getOverview,
  getZoneAnalytics,
  getHourlyHistory,
} from "../services/api";

import "./Analytics.css";

function Analytics() {
  const [dateRange, setDateRange] = useState("7");
  const [overview, setOverview] = useState(null);
  const [history, setHistory] = useState([]);
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadAnalytics() {
      try {
        setLoading(true);
        setError("");

        const [overviewData, historyData, zoneData] =
          await Promise.all([
            getOverview(),
            getHourlyHistory(Number(dateRange)),
            getZoneAnalytics(),
          ]);

        setOverview(overviewData);
        setHistory(historyData.history);
        setZones(zoneData);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadAnalytics();
  }, [dateRange]);

  const summary = useMemo(() => {
    if (history.length === 0) {
      return {
        average: 0,
        peak: 0,
        peakPeriod: "No data",
      };
    }

    const average =
      history.reduce(
        (sum, item) => sum + item.occupancy_percentage,
        0
      ) / history.length;

    const peakRecord = history.reduce((highest, item) =>
      item.occupancy_percentage > highest.occupancy_percentage
        ? item
        : highest
    );

    return {
      average: Number(average.toFixed(2)),
      peak: peakRecord.occupancy_percentage,
      peakPeriod: new Date(
        peakRecord.hour_start
      ).toLocaleString(),
    };
  }, [history]);

  const dailyData = useMemo(() => {
    const grouped = {};

    history.forEach((item) => {
      const date = new Date(item.hour_start);
      const key = date.toLocaleDateString();

      if (!grouped[key]) {
        grouped[key] = {
          day: key,
          total: 0,
          count: 0,
        };
      }

      grouped[key].total += item.occupancy_percentage;
      grouped[key].count += 1;
    });

    return Object.values(grouped).map((item) => ({
      day: item.day,
      occupancy: Number(
        (item.total / item.count).toFixed(2)
      ),
    }));
  }, [history]);

  const hourlyData = useMemo(() => {
    return history.map((item) => {
      const date = new Date(item.hour_start);

      return {
        hour: date.toLocaleString([], {
          month: "short",
          day: "numeric",
          hour: "numeric",
        }),
        occupancy: item.occupancy_percentage,
      };
    });
  }, [history]);

  const chartPoints = hourlyData
    .map((item, index) => {
      const x =
        40 +
        index * (520 / Math.max(hourlyData.length - 1, 1));

      const y = 190 - (item.occupancy / 100) * 160;

      return `${x},${y}`;
    })
    .join(" ");

  if (loading) {
    return (
      <div className="analytics-page">
        <p>Loading analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="analytics-page">
        <h2>Analytics Dashboard</h2>
        <p style={{ color: "red" }}>
          Unable to load analytics: {error}
        </p>
      </div>
    );
  }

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
          <option value="7">Last 7 Days</option>
          <option value="30">Last 30 Days</option>
        </select>
      </div>

      {/* Summary Cards */}
      <div className="analytics-summary">
        <div className="analytics-card">
          <p>Average Occupancy</p>
          <h2>{summary.average}%</h2>
          <span>Average across recorded hours</span>
        </div>

        <div className="analytics-card">
          <p>Peak Occupancy</p>
          <h2>{summary.peak}%</h2>
          <span>Highest recorded occupancy</span>
        </div>

        <div className="analytics-card">
          <p>Peak Period</p>
          <h2>{summary.peakPeriod}</h2>
          <span>Time of highest occupancy</span>
        </div>

        <div className="analytics-card">
          <p>Registered Bays</p>
          <h2>{overview.total_bays}</h2>
          <span>Active parking bays</span>
        </div>
      </div>

      {/* Hourly Occupancy Chart */}
      <div className="analytics-panel">
        <div className="panel-heading">
          <div>
            <h3>Hourly Occupancy Trend</h3>
            <p>Historical occupancy retrieved from the database</p>
          </div>
          <span className="chart-unit">Occupancy (%)</span>
        </div>

        {hourlyData.length > 0 ? (
          <div className="line-chart-container">
            <svg
              viewBox="0 0 580 230"
              className="line-chart"
              role="img"
              aria-label="Historical hourly parking occupancy chart"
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
                const x =
                  40 +
                  index * (520 / Math.max(hourlyData.length - 1, 1));

                const y = 190 - (item.occupancy / 100) * 160;

                return (
                  <g key={`${item.hour}-${index}`}>
                    <circle
                      cx={x}
                      cy={y}
                      r="3"
                      className="chart-point"
                    />

                    {index % Math.max(
                      Math.ceil(hourlyData.length / 8),
                      1
                    ) === 0 && (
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
        ) : (
          <p>No historical occupancy records available.</p>
        )}
      </div>

      {/* Daily Trend and Occupancy Distribution */}
      <div className="analytics-grid">
        <div className="analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Daily Occupancy Trend</h3>
              <p>Average occupancy by day</p>
            </div>
          </div>

          {dailyData.length > 0 ? (
            <div className="bar-chart">
              {dailyData.map((item) => (
                <div className="bar-item" key={item.day}>
                  <div className="bar-value">
                    {item.occupancy}%
                  </div>

                  <div className="bar-track">
                    <div
                      className="bar-fill"
                      style={{
                        height: `${item.occupancy}%`,
                      }}
                    />
                  </div>

                  <span>{item.day}</span>
                </div>
              ))}
            </div>
          ) : (
            <p>No daily data available.</p>
          )}
        </div>

        <div className="analytics-panel">
          <div className="panel-heading">
            <div>
              <h3>Current Occupancy Distribution</h3>
              <p>Current parking space distribution</p>
            </div>
          </div>

          <div className="distribution-content">
            <div
              className="donut-chart"
              style={{
                background: `conic-gradient(#0B6E4F ${overview.occupancy_percentage}%, #e5e9e3 ${overview.occupancy_percentage}%)`,
              }}
            >
              <div className="donut-center">
                <strong>
                  {overview.occupancy_percentage}%
                </strong>
                <span>Occupied</span>
              </div>
            </div>

            <div className="distribution-legend">
              <div>
                <span className="legend-dot occupied-dot" />
                Occupied
                <strong>{overview.occupied_bays}</strong>
              </div>

              <div>
                <span className="legend-dot available-dot" />
                Available
                <strong>{overview.available_bays}</strong>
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
            <p>Current occupancy by parking zone</p>
          </div>
        </div>

        <div className="zone-chart">
          {zones.map((zone) => (
            <div
              className="zone-chart-row"
              key={zone.zone_id}
            >
              <div className="zone-chart-info">
                <strong>{zone.zone_name}</strong>

                <span>
                  {zone.occupied_bays} / {zone.total_bays} bays
                  ({zone.occupancy_percentage}%)
                </span>
              </div>

              <div className="zone-progress-track">
                <div
                  className={`zone-progress-fill ${
                    zone.occupancy_percentage >= 80
                      ? "high-occupancy"
                      : ""
                  }`}
                  style={{
                    width: `${zone.occupancy_percentage}%`,
                  }}
                />
              </div>
            </div>
          ))}

          {zones.length === 0 && (
            <p>No active parking zones found.</p>
          )}
        </div>
      </div>

      <p className="analytics-disclaimer">
        Historical figures are calculated from hourly occupancy
        summaries. Current occupancy is retrieved from the database.
        Demo records may be simulated.
      </p>
    </div>
  );
}

export default Analytics;
