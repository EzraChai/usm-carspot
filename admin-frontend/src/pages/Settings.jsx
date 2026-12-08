
import { useState } from "react";
import "./Settings.css";

function Settings() {
  const [settings, setSettings] = useState({
    systemName: "CarSpot",
    campusName: "Universiti Sains Malaysia",
    occupancyThreshold: 80,
    longOccupancyLimit: 4,
    emailNotifications: true,
    violationNotifications: true,
    systemNotifications: false,
  });

  const [saved, setSaved] = useState(false);

  function handleChange(event) {
    const { name, value, type, checked } = event.target;

    setSettings((previous) => ({
      ...previous,
      [name]: type === "checkbox" ? checked : value,
    }));

    setSaved(false);
  }

  function handleSave(event) {
    event.preventDefault();

    // Frontend demonstration only.
    // Settings will be saved through FastAPI later.
    setSaved(true);
  }

  return (
    <div className="settings-page">
      <div className="settings-header">
        <div>
          <h1>Settings</h1>
          <p>Configure your CarSpot administration system.</p>
        </div>
      </div>

      <form onSubmit={handleSave}>
        {/* General Settings */}
        <section className="settings-section">
          <div className="settings-section-heading">
            <h2>General Settings</h2>
            <p>Basic information about your parking management system.</p>
          </div>

          <div className="settings-fields">
            <div className="settings-field">
              <label htmlFor="systemName">System Name</label>
              <input
                id="systemName"
                name="systemName"
                value={settings.systemName}
                onChange={handleChange}
              />
            </div>

            <div className="settings-field">
              <label htmlFor="campusName">Campus Name</label>
              <input
                id="campusName"
                name="campusName"
                value={settings.campusName}
                onChange={handleChange}
              />
            </div>
          </div>
        </section>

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
              <span className="integration-status">Integration Pending</span>
            </div>

            <div>
              <span>Database</span>
              <span className="integration-status">Integration Pending</span>
            </div>

            <div>
              <span>Occupancy Detection</span>
              <span className="integration-status">Integration Pending</span>
            </div>
          </div>
        </section>

        {/* Save Button */}
        <div className="settings-footer">
          {saved && (
            <span className="save-message">
              Settings updated in the current session.
            </span>
          )}

          <button type="submit" className="save-settings-button">
            Save Changes
          </button>
        </div>
      </form>
    </div>
  );
}

export default Settings;
