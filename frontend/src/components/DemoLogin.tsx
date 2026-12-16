import { useEffect, useState } from "react";
import { api, DemoAccountSummary, User } from "../api";
import { DietaryTagBadge } from "./UiHelpers";

interface DemoLoginProps {
  onLoggedIn: (user: User) => void;
}

export default function DemoLogin({ onLoggedIn }: DemoLoginProps) {
  const [accounts, setAccounts] = useState<DemoAccountSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyUser, setBusyUser] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listDemoAccounts()
      .then(setAccounts)
      .catch((err) =>
        setError(
          err instanceof Error
            ? err.message
            : "Could not reach backend at http://localhost:8000."
        )
      )
      .finally(() => setLoading(false));
  }, []);

  async function handleLogin(username: string) {
    setBusyUser(username);
    setError(null);
    try {
      const res = await api.demoLogin(username);
      onLoggedIn(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed.");
    } finally {
      setBusyUser(null);
    }
  }

  return (
    <div style={{ maxWidth: 820, margin: "28px auto" }}>
      <div className="card">
        <div className="row-wrap" style={{ marginBottom: 8 }}>
          <div className="brand-badge">SC</div>
          <div>
            <h1 className="page-title" style={{ fontSize: "1.4rem" }}>
              Swiggy Campus Collective — Demo Sign In
            </h1>
            <p className="page-subtitle">
              Choose a seeded demo student account. Open another browser tab or window to test
              multi-user group ordering.
            </p>
          </div>
        </div>

        <div className="alert alert-info" style={{ marginTop: 14 }}>
          <strong>Local Prototype Notice:</strong> Demo authentication is stored per browser tab (
          <code>sessionStorage</code>) so you can log into different student accounts side by side.
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        {loading ? (
          <p className="muted">Loading demo student accounts...</p>
        ) : (
          <div className="grid-2" style={{ marginTop: 14 }}>
            {accounts.map((acc) => (
              <div
                key={acc.id}
                style={{
                  border: "1px solid var(--border)",
                  borderRadius: "var(--radius-sm)",
                  padding: 14,
                  background: "var(--bg)",
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "space-between",
                  gap: 10,
                }}
              >
                <div>
                  <div className="row-between">
                    <strong>{acc.name}</strong>
                    <span className="small muted">@{acc.username}</span>
                  </div>
                  <div className="small muted">
                    {acc.display_name} · {acc.year_section || acc.campus_name}
                  </div>
                  <div className="row-wrap" style={{ marginTop: 8 }}>
                    {acc.dietary_tags.map((t) => (
                      <DietaryTagBadge key={t} tag={t} />
                    ))}
                    {acc.allergy_tags.map((a) => (
                      <span key={a} className="badge badge-red">
                        Allergy: {a}
                      </span>
                    ))}
                  </div>
                </div>
                <button
                  className="btn btn-primary"
                  disabled={busyUser !== null}
                  onClick={() => handleLogin(acc.username)}
                >
                  {busyUser === acc.username ? "Signing in..." : `Sign in as ${acc.name}`}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
