import { useEffect, useState } from "react";
import {
  getSystemSettings,
  updateSystemSettings,
  getSystemStatus,
} from "../services/api";
import "./Settings.css";

const defaultSettings = {
  occupancyThreshold: 80,
  longOccupancyLimit: 4,
  emailNotifications: true,
  violationNotifications: true,
  systemNotifications: false,
};

const defaultStatus = {
  api: null,
  database: null,
  scheduler: null,
};

function Settings() {
  const [settings, setSettings] = useState(defaultSettings);
  const [status, setStatus] = useState(defaultStatus);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadSettings() {
      try {
        setLoading(true);
        setError("");

        const [settingsData, statusData] = await Promise.all([
          getSystemSettings(),
          getSystemStatus(),
        ]);

        setSettings({
          occupancyThreshold: settingsData.occupancy_threshold,
          longOccupancyLimit: settingsData.long_occupancy_limit_hours,
          emailNotifications: settingsData.email_notifications,
          violationNotifications: settingsData.violation_notifications,
          systemNotifications: settingsData.system_notifications,
        });

        setStatus(statusData);
      } catch (err) {
        setError(err.message || "Failed to load settings.");
      } finally {
        setLoading(false);
      }
    }

    loadSettings();
  }, []);

  function handleChange(event) {
    const { name, value, type, checked } = event.target;

    setSettings((previous) => ({
      ...previous,
      [name]: type === "checkbox" ? checked : value,
    }));

    setSaved(false);
  }

  async function handleSave(event) {
    event.preventDefault();

    setSaving(true);
    setError("");

    try {
      const data = await updateSystemSettings({
        occupancy_threshold: Number(settings.occupancyThreshold),
        long_occupancy_limit_hours: Number(settings.longOccupancyLimit),
        email_notifications: settings.emailNotifications,
        violation_notifications: settings.violationNotifications,
        system_notifications: settings.systemNotifications,
      });

      setSettings({
        occupancyThreshold: data.occupancy_threshold,
        longOccupancyLimit: data.long_occupancy_limit_hours,
        emailNotifications: data.email_notifications,
        violationNotifications: data.violation_notifications,
        systemNotifications: data.system_notifications,
      });

      setSaved(true);
    } catch (err) {
      setError(err.message || "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  function statusLabel(value, okText, failText) {
    if (value === null) {
      return "Checking...";
    }

    return value ? okText : failText;
  }

  return (
    <div className="settings-page">
      <div className="settings-header">
        <div>
          <h1>Settings</h1>
          <p>Configure your CarSpot administration system.</p>
        </div>
      </div>

      {error && <div className="parking-error">{error}</div>}

      {loading ? (
        <p className="settings-loading">Loading settings...</p>
      ) : (
        <form onSubmit={handleSave}>
          {/* Parking Settings */}
          <section className="settings-section">
            <div className="settings-section-heading">
              <h2>Parking Settings</h2>
              <p>Configure occupancy monitoring and violation thresholds.</p>
            </div>

            <div className="settings-fields">
              <div className="settings-field">
                <label htmlFor="occupancyThreshold">
                  High Occupancy Threshold (%)
                </label>
                <input
                  id="occupancyThreshold"
                  name="occupancyThreshold"
                  type="number"
                  min="1"
                  max="100"
                  value={settings.occupancyThreshold}
                  onChange={handleChange}
                  disabled={saving}
                />
                <small>
                  A zone is considered highly occupied when it reaches this
                  percentage of its capacity.
                </small>
              </div>

              <div className="settings-field">
                <label htmlFor="longOccupancyLimit">
                  Long Occupancy Limit (hours)
                </label>
                <input
                  id="longOccupancyLimit"
                  name="longOccupancyLimit"
                  type="number"
                  min="1"
                  max="24"
                  value={settings.longOccupancyLimit}
                  onChange={handleChange}
                  disabled={saving}
                />
                <small>
                  Example threshold for identifying potentially excessive
                  parking duration.
                </small>
              </div>
            </div>
          </section>

          {/* Notification Settings */}
          <section className="settings-section">
            <div className="settings-section-heading">
              <h2>Notification Settings</h2>
              <p>Choose which system notifications administrators receive.</p>
            </div>

            <div className="notification-options">
              <label className="notification-option">
                <div>
                  <strong>Email Notifications</strong>
                  <p>Receive system updates through email.</p>
                </div>

                <input
                  type="checkbox"
                  name="emailNotifications"
                  checked={settings.emailNotifications}
                  onChange={handleChange}
                  disabled={saving}
                />
              </label>

              <label className="notification-option">
                <div>
                  <strong>Violation Notifications</strong>
                  <p>Receive notifications when new violations are detected.</p>
                </div>

                <input
                  type="checkbox"
                  name="violationNotifications"
                  checked={settings.violationNotifications}
                  onChange={handleChange}
                  disabled={saving}
                />
              </label>

              <label className="notification-option">
                <div>
                  <strong>System Notifications</strong>
                  <p>Receive system status and maintenance notifications.</p>
                </div>

                <input
                  type="checkbox"
                  name="systemNotifications"
                  checked={settings.systemNotifications}
                  onChange={handleChange}
                  disabled={saving}
                />
              </label>
            </div>
          </section>

          {/* System Information */}
          <section className="settings-section">
            <div className="settings-section-heading">
              <h2>System Information</h2>
              <p>Current application integration status.</p>
            </div>

            <div className="system-information">
              <div>
                <span>Application</span>
                <strong>CarSpot Admin Dashboard</strong>
              </div>

              <div>
                <span>Frontend</span>
                <strong>React + Vite</strong>
              </div>

              <div>
                <span>Backend</span>
                <span
                  className={`integration-status ${
                    status.api === null
                      ? ""
                      : status.api
                        ? "ok"
                        : "issue"
                  }`}
                >
                  {statusLabel(status.api, "Connected", "Offline")}
                </span>
              </div>

              <div>
                <span>Database</span>
                <span
                  className={`integration-status ${
                    status.database === null
                      ? ""
                      : status.database
                        ? "ok"
                        : "issue"
                  }`}
                >
                  {statusLabel(status.database, "Connected", "Offline")}
                </span>
              </div>

              <div>
                <span>Occupancy Detection</span>
                <span
                  className={`integration-status ${
                    status.scheduler === null
                      ? ""
                      : status.scheduler
                        ? "ok"
                        : "issue"
                  }`}
                >
                  {statusLabel(status.scheduler, "Active", "Inactive")}
                </span>
              </div>
            </div>
          </section>

          {/* Save Button */}
          <div className="settings-footer">
            {saved && (
              <span className="save-message">
                Settings saved to the database.
              </span>
            )}

            <button
              type="submit"
              className="save-settings-button"
              disabled={saving}
            >
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

export default Settings;
