import { useCallback, useEffect, useState } from "react";
import { api, FoodMemoryStatus } from "../api";
import { formatDateTime, formatPaise, GroupTypeBadge } from "../components/UiHelpers";

interface FoodMemoryProps {
  groupId: number | null;
  onGoToGroups: () => void;
}

export default function FoodMemory({ groupId, onGoToGroups }: FoodMemoryProps) {
  const [memory, setMemory] = useState<FoodMemoryStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMemory = useCallback(async () => {
    if (groupId == null) {
      setMemory(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await api.getFoodMemory(groupId);
      setMemory(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load Group Food Memory.");
    } finally {
      setLoading(false);
    }
  }, [groupId]);

  useEffect(() => {
    loadMemory();
  }, [loadMemory]);

  if (groupId == null) {
    return (
      <div className="card">
        <h1 className="page-title">Group Food Memory</h1>
        <p className="page-subtitle">
          Select or open a permanent group first to inspect its completed-order food memory.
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
          <div className="row-wrap" style={{ marginBottom: 6 }}>
            <h1 className="page-title">Group Food Memory</h1>
            {memory && <GroupTypeBadge type={memory.group_type} />}
          </div>
          <p className="page-subtitle">
            Rebuildable collective summary from completed permanent-group orders only.
          </p>
        </div>
        <button className="btn" onClick={loadMemory} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh Memory"}
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {loading && !memory ? (
        <div className="card">Loading Group Food Memory...</div>
      ) : memory?.status === "NOT_APPLICABLE_TEMPORARY" ? (
        <div className="card">
          <div className="alert alert-info" style={{ marginBottom: 12 }}>
            <strong>Temporary Group Policy:</strong> {memory.message}
          </div>
          <p className="small muted" style={{ margin: 0 }}>
            Temporary groups use only currently joined active members&apos; preferences and
            restrictions for single-meal recommendations and discard context after closing.
          </p>
        </div>
      ) : memory?.status === "EMPTY" ? (
        <div className="card">
          <div className="alert alert-warning" style={{ marginBottom: 12 }}>
            <strong>No Food Memory Yet (0 Completed Orders):</strong> {memory.message}
          </div>
          <p className="small muted" style={{ margin: 0 }}>
            Cancelled or incomplete orders never build Group Food Memory. Once the group completes
            its manually selected first order, memory and second-order recommendations unlock
            automatically.
          </p>
        </div>
      ) : memory?.status === "READY" ? (
        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="grid-3">
            <div className="card">
              <div className="small muted">Completed Group Orders</div>
              <div className="stat-value">{memory.completed_order_count}</div>
              <div className="small muted">
                Last rebuilt {formatDateTime(memory.updated_at)}
              </div>
            </div>
            <div className="card">
              <div className="small muted">Average Order Spend</div>
              <div className="stat-value">
                {formatPaise(memory.spending_patterns.average_order_paise)}
              </div>
              <div className="small muted">
                Total: {formatPaise(memory.spending_patterns.total_spent_paise)} · Range:{" "}
                {formatPaise(memory.spending_patterns.min_order_paise)}–
                {formatPaise(memory.spending_patterns.max_order_paise)}
              </div>
            </div>
            <div className="card">
              <div className="small muted">Spending Trend</div>
              <div className="stat-value" style={{ fontSize: "1.25rem", marginTop: 4 }}>
                {memory.spending_patterns.trend.replace(/_/g, " ")}
              </div>
              <div className="small muted">
                {memory.spending_patterns.last_order_paise != null
                  ? `Latest order: ${formatPaise(memory.spending_patterns.last_order_paise)}`
                  : "From completed orders"}
              </div>
            </div>
          </div>

          {memory.repetition_indicators.length > 0 && (
            <div className="card">
              <h2 className="card-title">Repetition Indicators</h2>
              <div className="row-wrap">
                {memory.repetition_indicators.map((ind, i) => (
                  <span key={i} className="badge badge-amber">
                    {ind}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Favourite Cuisines</h2>
              {memory.favorite_cuisines.length === 0 ? (
                <p className="small muted">No cuisine history yet.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {memory.favorite_cuisines.map((c) => (
                    <div
                      key={c.cuisine}
                      style={{
                        border: "1px solid var(--border)",
                        borderRadius: "var(--radius-sm)",
                        padding: 10,
                        background: "var(--bg)",
                      }}
                    >
                      <div className="row-between">
                        <strong>{c.cuisine}</strong>
                        <span className="badge badge-blue">{c.share_percent}% of items</span>
                      </div>
                      <div className="small muted" style={{ marginTop: 4 }}>
                        {c.order_count} order(s) · {c.item_count} item(s)
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card">
              <h2 className="card-title">Common Meal Timings</h2>
              {memory.common_meal_times.length === 0 ? (
                <p className="small muted">No meal timing data yet.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {memory.common_meal_times.map((mt) => (
                    <div
                      key={mt.meal_time}
                      style={{
                        border: "1px solid var(--border)",
                        borderRadius: "var(--radius-sm)",
                        padding: 10,
                        background: "var(--bg)",
                      }}
                    >
                      <div className="row-between">
                        <strong>{mt.meal_time.replace(/_/g, " ")}</strong>
                        <span className="badge badge-neutral">{mt.share_percent}%</span>
                      </div>
                      <div className="small muted" style={{ marginTop: 4 }}>
                        {mt.order_count} completed order(s)
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h2 className="card-title">Frequently Ordered Dishes</h2>
              {memory.frequent_dishes.length === 0 ? (
                <p className="small muted">No dishes recorded.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {memory.frequent_dishes.map((d) => (
                    <div
                      key={d.menu_item_id}
                      style={{
                        border: "1px solid var(--border)",
                        borderRadius: "var(--radius-sm)",
                        padding: 10,
                        background: "var(--bg)",
                      }}
                    >
                      <div className="row-between">
                        <strong>{d.name}</strong>
                        {d.is_repeated ? (
                          <span className="badge badge-amber">Repeated ({d.order_count}x)</span>
                        ) : (
                          <span className="badge badge-neutral">{d.order_count} order</span>
                        )}
                      </div>
                      <div className="small muted" style={{ marginTop: 4 }}>
                        {d.restaurant_name} · {d.cuisine} · {d.total_quantity} qty total
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card">
              <h2 className="card-title">Repeated Restaurants</h2>
              {memory.repeated_restaurants.length === 0 ? (
                <p className="small muted">No restaurant history yet.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {memory.repeated_restaurants.map((r) => (
                    <div
                      key={r.restaurant_id}
                      style={{
                        border: "1px solid var(--border)",
                        borderRadius: "var(--radius-sm)",
                        padding: 10,
                        background: "var(--bg)",
                      }}
                    >
                      <div className="row-between">
                        <strong>{r.restaurant_name}</strong>
                        {r.is_repeated ? (
                          <span className="badge badge-green">Repeat Spot ({r.order_count}x)</span>
                        ) : (
                          <span className="badge badge-neutral">1 order</span>
                        )}
                      </div>
                      <div className="small muted" style={{ marginTop: 4 }}>
                        {r.cuisine} · {r.item_count} item(s) ordered
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <h2 className="card-title">Recent Group Choices</h2>
            {memory.recent_choices.length === 0 ? (
              <p className="small muted">No recent choices.</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {memory.recent_choices.map((rc) => (
                  <div
                    key={rc.order_id}
                    style={{
                      border: "1px solid var(--border)",
                      borderRadius: "var(--radius-sm)",
                      padding: 12,
                      background: "var(--bg)",
                    }}
                  >
                    <div className="row-between">
                      <strong>
                        Order #{rc.order_id} · {rc.meal_time.replace(/_/g, " ")}
                      </strong>
                      <strong>{formatPaise(rc.total_paise)}</strong>
                    </div>
                    <div className="small muted" style={{ marginTop: 4 }}>
                      {rc.restaurants.join(", ")} · {formatDateTime(rc.completed_at)}
                    </div>
                    <div className="row-wrap" style={{ marginTop: 6 }}>
                      {rc.dishes.map((dish, idx) => (
                        <span key={idx} className="badge badge-neutral">
                          {dish}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
