import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/auth";
import "./Login.css";

function Login() {
  const { signIn } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      await signIn(email, password);
      navigate(location.state?.from?.pathname || "/", { replace: true });
    } catch (loginError) {
      setError(loginError.message || "Unable to sign in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-shell">
      <section className="login-brand" aria-label="CarSpot Admin Portal">
        <div className="login-brand-header">
          <div className="login-brand-icon" aria-hidden="true">C</div>
          <div>
            <strong>CarSpot</strong>
            <span>Admin Portal</span>
          </div>
        </div>
        <div className="login-brand-message">
          <h1>Parking operations, clearly in view.</h1>
          <p>Manage lots, review violations, and monitor system health.</p>
        </div>
        <p className="login-brand-footer">CarSpot Administration</p>
      </section>

      <section className="login-main">
        <div className="login-form-wrap">
          <h2 id="login-title">Sign in</h2>
          <p className="login-intro">Use your administrator account to continue.</p>

          <form
            className="login-form"
            aria-labelledby="login-title"
            onSubmit={handleSubmit}
          >
            <div className="login-field">
              <label htmlFor="admin-email">Email</label>
              <input
                id="admin-email"
                name="email"
                type="email"
                autoComplete="username"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                maxLength={255}
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  setError("");
                }}
                aria-describedby={error ? "login-error" : undefined}
                aria-invalid={Boolean(error)}
                required
                disabled={submitting}
              />
            </div>

            <div className="login-field">
              <label htmlFor="admin-password">Password</label>
              <div className="login-password-control">
                <input
                  id="admin-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value);
                    setError("");
                  }}
                  aria-describedby={error ? "login-error" : undefined}
                  aria-invalid={Boolean(error)}
                  required
                  disabled={submitting}
                />
                <button
                  type="button"
                  className="password-visibility"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  aria-pressed={showPassword}
                  onClick={() => setShowPassword((visible) => !visible)}
                  disabled={submitting}
                >
                  {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                </button>
              </div>
            </div>

            {error && (
              <p className="login-error" id="login-error" role="alert">
                {error}
              </p>
            )}

            <button
              className="login-submit"
              type="submit"
              disabled={submitting}
            >
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <p className="login-help">
            Need an account? Contact your system administrator.
          </p>
        </div>
      </section>
    </main>
  );
}

export default Login;
