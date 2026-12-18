import { FormEvent, useState } from "react";
import { api, GroupDetail, GroupSummary, GroupType } from "../api";
import { formatPaise, GroupStatusBadge, GroupTypeBadge } from "../components/UiHelpers";

interface GroupsProps {
  groups: GroupSummary[];
  onRefreshGroups: () => Promise<void>;
  onOpenGroup: (groupId: number) => void;
}

export default function Groups({ groups, onRefreshGroups, onOpenGroup }: GroupsProps) {
  const [name, setName] = useState("");
  const [groupType, setGroupType] = useState<GroupType>("PERMANENT");
  const [budgetRupees, setBudgetRupees] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!name.trim()) {
      setError("Please enter a group name.");
      return;
    }

    const parsedRupees = budgetRupees.trim() ? Number(budgetRupees) : null;
    if (parsedRupees !== null && (!Number.isFinite(parsedRupees) || parsedRupees < 0)) {
      setError("Budget must be a non-negative rupee amount.");
      return;
    }

    setBusy(true);
    try {
      const created: GroupDetail = await api.createGroup({
        name: name.trim(),
        group_type: groupType,
        budget_paise: parsedRupees !== null ? Math.round(parsedRupees * 100) : null,
        budget_period: groupType === "TEMPORARY" ? "ORDER" : "WEEKLY",
      });
      setName("");
      setBudgetRupees("");
      setSuccess(`Created "${created.name}" with join code ${created.join_code}.`);
      await onRefreshGroups();
      onOpenGroup(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create group.");
    } finally {
      setBusy(false);
    }
  }

  async function handleJoin(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    if (!joinCode.trim()) {
      setError("Enter a join code.");
      return;
    }

    setBusy(true);
    try {
      const joined = await api.joinGroup(joinCode.trim().toUpperCase());
      setJoinCode("");
      setSuccess(`Joined "${joined.name}"!`);
      await onRefreshGroups();
      onOpenGroup(joined.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not join group.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Campus Groups</h1>
          <p className="page-subtitle">
            Create a temporary one-meal group or a permanent recurring squad, or join via code.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="grid-2" style={{ marginBottom: 22 }}>
        <form className="card" onSubmit={handleCreate}>
          <h2 className="card-title">Create a New Group</h2>
          <div className="field">
            <label htmlFor="group-name">Group Name</label>
            <input
              id="group-name"
              className="input"
              placeholder="e.g., Hostel H4 Late-Night Crew"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="group-type">Group Type</label>
            <select
              id="group-type"
              className="select"
              value={groupType}
              onChange={(e) => setGroupType(e.target.value as GroupType)}
            >
              <option value="PERMANENT">
                PERMANENT — Recurring orders, Group Food Memory &amp; Rewards
              </option>
              <option value="TEMPORARY">
                TEMPORARY — Single meal, closes after order, no persistent memory
              </option>
            </select>
          </div>

          <div className="field">
            <label htmlFor="group-budget">Optional Group Budget (₹)</label>
            <input
              id="group-budget"
              className="input"
              type="number"
              min="0"
              step="1"
              placeholder="e.g., 600"
              value={budgetRupees}
              onChange={(e) => setBudgetRupees(e.target.value)}
            />
          </div>

          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? "Creating..." : "Create Group"}
          </button>
        </form>

        <form className="card" onSubmit={handleJoin}>
          <h2 className="card-title">Join Using a Code</h2>
          <p className="muted small" style={{ marginTop: 0 }}>
            Ask a friend for their 6-character group code. Closed or expired temporary groups cannot
            be joined.
          </p>
          <div className="alert alert-info" style={{ marginBottom: 12 }}>
            <strong>Seeded Demo Codes:</strong> Use <span className="code-chip">H4CREW</span>{" "}
            (Permanent w/ history), <span className="code-chip">CSE1ST</span> (Permanent 1st order
            lock), or <span className="code-chip">LIBTMP</span> (Temporary group) after running{" "}
            <code>python -m backend.seed --reset</code>.
          </div>
          <div className="field">
            <label htmlFor="join-code">Join Code</label>
            <input
              id="join-code"
              className="input"
              placeholder="e.g., A7K9PQ"
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              style={{ textTransform: "uppercase", letterSpacing: "0.08em", fontWeight: 700 }}
            />
          </div>
          <button className="btn btn-primary" type="submit" disabled={busy}>
            {busy ? "Joining..." : "Join Group"}
          </button>
        </form>
      </div>

      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <h2 className="card-title" style={{ margin: 0 }}>
            Your Groups ({groups.length})
          </h2>
        </div>

        {groups.length === 0 ? (
          <p className="muted">You haven&apos;t joined any groups yet. Create or join one above.</p>
        ) : (
          <div className="grid-2">
            {groups.map((g) => (
              <div
                key={g.id}
                className="card"
                style={{ background: "var(--bg)", boxShadow: "none" }}
              >
                <div className="row-between" style={{ marginBottom: 8 }}>
                  <strong>{g.name}</strong>
                  <GroupStatusBadge status={g.status} />
                </div>
                <div className="row-wrap" style={{ marginBottom: 10 }}>
                  <GroupTypeBadge type={g.group_type} />
                  <span className="code-chip">{g.join_code}</span>
                  <span className="badge badge-orange">
                    {g.achieved_reward_count ?? 0}/{g.total_rewards_count ?? 5} Milestones (Sim)
                  </span>
                  {g.group_type === "PERMANENT" && g.completed_order_count === 0 && (
                    <span className="badge badge-neutral">Manual 1st Order</span>
                  )}
                </div>
                <div className="small muted" style={{ marginBottom: 12 }}>
                  Members: <strong>{g.active_member_count}</strong> · Completed orders:{" "}
                  <strong>{g.completed_order_count}</strong> · Total spent:{" "}
                  <strong>{formatPaise(g.total_spent_paise)}</strong>
                  {g.budget_paise != null && ` · Budget: ${formatPaise(g.budget_paise)}`}
                </div>
                <button className="btn btn-sm btn-primary" onClick={() => onOpenGroup(g.id)}>
                  Open Group Room
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
