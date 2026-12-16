import { useEffect, useState } from "react";
import { api, FoodMemoryStatus, RecommendationResponse } from "../api";
import { GroupTypeBadge } from "../components/UiHelpers";

interface FoodMemoryProps {
  groupId: number | null;
  onGoToGroups: () => void;
}

export default function FoodMemory({ groupId, onGoToGroups }: FoodMemoryProps) {
  const [memoryStatus, setMemoryStatus] = useState<FoodMemoryStatus | null>(null);
  const [recContract, setRecContract] = useState<RecommendationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (groupId == null) {
      setMemoryStatus(null);
      setRecContract(null);
      return;
    }
    setError(null);
    api
      .getFoodMemory(groupId)
      .then(setMemoryStatus)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load Food Memory."));
  }, [groupId]);

  async function handleCheckRecommendationContract() {
    if (groupId == null) return;
    setError(null);
    try {
      const res = await api.requestRecommendations(groupId);
      setRecContract(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check recommendation contract.");
    }
  }

  if (groupId == null) {
    return (
      <div className="card">
        <h1 className="page-title">Group Food Memory (Stage 2)</h1>
        <p className="page-subtitle">
          Select or open a group first to inspect its Stage 2 Food Memory readiness.
        </p>
        <div style={{ marginTop: 14 }}>
          <button className="btn btn-primary" onClick={onGoToGroups}>
            Go to Groups
          </button>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Group Food Memory &amp; Intelligence</h1>
          <p className="page-subtitle">
            Stage 1 structural placeholder — AI memory analytics and C++17 recommendations arrive in
            Stage 2.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: 18 }}>
        <div className="row-between" style={{ marginBottom: 10 }}>
          <h2 className="card-title" style={{ margin: 0 }}>
            Stage 2 Feature Status
          </h2>
          {memoryStatus && <GroupTypeBadge type={memoryStatus.group_type} />}
        </div>

        <div className="alert alert-info">
          <strong>Not Yet Implemented in Stage 1:</strong>{" "}
          {memoryStatus?.message ||
            "Group Food Memory and group intelligence will be available in the next stage."}
        </div>

        <div className="grid-3" style={{ marginTop: 14 }}>
          <div className="card" style={{ background: "var(--bg)", boxShadow: "none" }}>
            <div className="small muted">Contract Status</div>
            <div style={{ fontWeight: 700, marginTop: 4 }}>{memoryStatus?.status ?? "LOADING"}</div>
          </div>
          <div className="card" style={{ background: "var(--bg)", boxShadow: "none" }}>
            <div className="small muted">Completed Orders Recorded</div>
            <div className="stat-value">{memoryStatus?.completed_order_count ?? 0}</div>
          </div>
          <div className="card" style={{ background: "var(--bg)", boxShadow: "none" }}>
            <div className="small muted">Persistent Memory Enabled</div>
            <div style={{ fontWeight: 700, marginTop: 4 }}>
              {memoryStatus?.group_type === "TEMPORARY"
                ? "No (Temporary groups never retain memory)"
                : "Pending Stage 2"}
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h2 className="card-title">Stage 2 Recommendation Contract Check</h2>
        <p className="small muted" style={{ marginTop: 0 }}>
          Permanent groups require at least one completed order before recommendations become
          eligible. Test the established Stage 1 API contract below:
        </p>
        <button className="btn" onClick={handleCheckRecommendationContract}>
          Check Recommendation Endpoint Contract
        </button>

        {recContract && (
          <div className="alert alert-warning" style={{ marginTop: 14, marginBottom: 0 }}>
            <div>
              <strong>Status:</strong> {recContract.status}
            </div>
            <div>
              <strong>Reason:</strong> {recContract.eligibility_reason || recContract.reason}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
