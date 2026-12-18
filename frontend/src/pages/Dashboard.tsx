import { FormEvent, useState } from "react";
import { api, GroupSummary, Order, User } from "../api";
import {
  DietaryTagBadge,
  formatDateTime,
  formatPaise,
  GroupStatusBadge,
  GroupTypeBadge,
} from "../components/UiHelpers";

interface DashboardProps {
  user: User;
  groups: GroupSummary[];
  recentOrders: Order[];
  onRefreshAll: () => Promise<void>;
  onUserUpdated: (user: User) => void;
  onOpenGroup: (groupId: number) => void;
  onGoToGroups: () => void;
}

export default function Dashboard({
  user,
  groups,
  recentOrders,
  onRefreshAll,
  onUserUpdated,
  onOpenGroup,
  onGoToGroups,
}: DashboardProps) {
  const [cuisinesText, setCuisinesText] = useState(
    user.food_preferences.cuisine_preferences.join(", ")
  );
  const [dietaryText, setDietaryText] = useState(user.food_preferences.dietary_tags.join(", "));
  const [allergiesText, setAllergiesText] = useState(user.food_preferences.allergy_tags.join(", "));
  const [dislikesText, setDislikesText] = useState(user.food_preferences.dislikes.join(", "));
  const [quickJoinCode, setQuickJoinCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const activeGroups = groups.filter((g) => g.status === "ACTIVE");
  const totalGroupSpendPaise = groups.reduce((acc, g) => acc + g.total_spent_paise, 0);
  const totalRewardsUnlocked = groups.reduce((acc, g) => acc + (g.achieved_reward_count ?? 0), 0);

  async function handleQuickJoin(e: FormEvent) {
    e.preventDefault();
    if (!quickJoinCode.trim()) return;
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const joined = await api.joinGroup(quickJoinCode.trim().toUpperCase());
      setQuickJoinCode("");
      await onRefreshAll();
      onOpenGroup(joined.id);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Could not join group.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSavePreferences(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    setMsg(null);
    const splitCsv = (val: string) =>
      val
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

    try {
      const updated = await api.updatePreferences({
        cuisine_preferences: splitCsv(cuisinesText),
        dietary_tags: splitCsv(dietaryText),
        allergy_tags: splitCsv(allergiesText),
        dislikes: splitCsv(dislikesText),
      });
      onUserUpdated(updated);
      setMsg("Food preferences & restrictions saved.");
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Could not update preferences.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Welcome, {user.name}</h1>
          <p className="page-subtitle">
            {user.profile?.display_name || user.username} · {user.profile?.campus_name || "Campus"}{" "}
            {user.profile?.year_section ? `(${user.profile.year_section})` : ""}
          </p>
        </div>
        <div className="row-wrap">
          <button className="btn btn-primary" onClick={onGoToGroups}>
            + Create Group
          </button>
          <form className="row-wrap" onSubmit={handleQuickJoin}>
            <input
              className="input"
              style={{ width: 150, textTransform: "uppercase" }}
              placeholder="Join code..."
              value={quickJoinCode}
              onChange={(e) => setQuickJoinCode(e.target.value.toUpperCase())}
            />
            <button className="btn" type="submit" disabled={busy}>
              Join
            </button>
          </form>
        </div>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <div className="grid-3" style={{ marginBottom: 20 }}>
        <div className="card">
          <div className="small muted">Active Groups</div>
          <div className="stat-value">{activeGroups.length}</div>
          <div className="small muted">
            {groups.length} total joined · {totalRewardsUnlocked} simulated milestone(s) unlocked
          </div>
        </div>
        <div className="card">
          <div className="small muted">Total Group Spend (Completed)</div>
          <div className="stat-value">{formatPaise(totalGroupSpendPaise)}</div>
          <div className="small muted">Calculated from completed simulated orders only</div>
        </div>
        <div className="card">
          <div className="small muted">Your Dietary Profile</div>
          <div className="row-wrap" style={{ marginTop: 8 }}>
            {user.food_preferences.dietary_tags.map((t) => (
              <DietaryTagBadge key={t} tag={t} />
            ))}
            {user.food_preferences.allergy_tags.map((a) => (
              <span key={a} className="badge badge-red">
                Allergy: {a}
              </span>
            ))}
            {user.food_preferences.dietary_tags.length === 0 &&
              user.food_preferences.allergy_tags.length === 0 && (
                <span className="small muted">No tags set</span>
              )}
          </div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 20 }}>
        <div className="card">
          <div className="row-between" style={{ marginBottom: 12 }}>
            <h2 className="card-title" style={{ margin: 0 }}>
              Active Groups
            </h2>
            <button className="btn btn-sm" onClick={onGoToGroups}>
              Manage All
            </button>
          </div>
          {activeGroups.length === 0 ? (
            <p className="muted small">
              No active groups yet. Create a new group or enter a join code above.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {activeGroups.map((g) => (
                <div
                  key={g.id}
                  style={{
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius-sm)",
                    padding: 12,
                    background: "var(--bg)",
                  }}
                >
                  <div className="row-between" style={{ marginBottom: 6 }}>
                    <strong>{g.name}</strong>
                    <GroupStatusBadge status={g.status} />
                  </div>
                  <div className="row-wrap" style={{ marginBottom: 8 }}>
                    <GroupTypeBadge type={g.group_type} />
                    <span className="code-chip">{g.join_code}</span>
                    <span className="small muted">{g.active_member_count} members</span>
                    <span className="badge badge-orange">
                      {g.achieved_reward_count ?? 0}/{g.total_rewards_count ?? 5} Milestones (Sim)
                    </span>
                  </div>
                  <div className="row-between">
                    <span className="small muted">
                      Spent: <strong>{formatPaise(g.total_spent_paise)}</strong>
                      {g.budget_paise != null && ` / ${formatPaise(g.budget_paise)}`}
                    </span>
                    <button className="btn btn-sm btn-primary" onClick={() => onOpenGroup(g.id)}>
                      Enter Room
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <h2 className="card-title">Recent Completed Orders</h2>
          {recentOrders.length === 0 ? (
            <p className="muted small">
              No completed orders yet. Open a group room, add items to the shared cart, and run
              simulated checkout.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {recentOrders.map((ord) => (
                <div
                  key={ord.id}
                  style={{
                    border: "1px solid var(--border)",
                    borderRadius: "var(--radius-sm)",
                    padding: 12,
                    background: "var(--bg)",
                  }}
                >
                  <div className="row-between">
                    <strong>
                      {ord.group_name} · Order #{ord.id}
                    </strong>
                    <strong>{formatPaise(ord.total_paise)}</strong>
                  </div>
                  <div className="small muted" style={{ marginTop: 4 }}>
                    Pickup: {ord.pickup_point.name} · {formatDateTime(ord.completed_at)}
                  </div>
                  <div className="row-wrap" style={{ marginTop: 6 }}>
                    {ord.members.map((m) => (
                      <span key={m.user_id} className="badge badge-neutral">
                        {m.name}: {formatPaise(m.contribution_paise)}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <form className="card" onSubmit={handleSavePreferences}>
        <h2 className="card-title">Your Food Preferences &amp; Safety Restrictions</h2>
        <p className="small muted" style={{ marginTop: 0 }}>
          Comma-separated tags. Active members&apos; allergies and dietary restrictions are checked
          during order preview.
        </p>
        <div className="grid-2">
          <div className="field">
            <label htmlFor="pref-cuisines">Cuisine Preferences</label>
            <input
              id="pref-cuisines"
              className="input"
              value={cuisinesText}
              onChange={(e) => setCuisinesText(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="pref-diet">Dietary Tags (e.g., VEG, VEGAN, NON_VEG)</label>
            <input
              id="pref-diet"
              className="input"
              value={dietaryText}
              onChange={(e) => setDietaryText(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="pref-allergies">Allergies (e.g., PEANUTS, DAIRY)</label>
            <input
              id="pref-allergies"
              className="input"
              value={allergiesText}
              onChange={(e) => setAllergiesText(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="pref-dislikes">Dislikes</label>
            <input
              id="pref-dislikes"
              className="input"
              value={dislikesText}
              onChange={(e) => setDislikesText(e.target.value)}
            />
          </div>
        </div>
        <button className="btn btn-primary" type="submit" disabled={busy}>
          Save Preferences
        </button>
      </form>
    </div>
  );
}
