import { useCallback, useEffect, useState } from "react";
import {
  api,
  BudgetPeriod,
  BudgetSummary,
  Cart,
  GroupDetail,
  MenuItem,
  Order,
  PickupPoint,
  RecommendationResponse,
  Restaurant,
  RewardsResponse,
} from "../api";
import {
  ConfirmModal,
  DietaryTagBadge,
  formatDateTime,
  formatPaise,
  GroupStatusBadge,
  GroupTypeBadge,
  RewardStatusBadge,
} from "../components/UiHelpers";

interface GroupRoomProps {
  groupId: number;
  selectedPickupPointId: number | null;
  onSelectPickupPoint: (id: number | null) => void;
  onOpenCart: () => void;
  onOpenFoodMemory: () => void;
  onBackToGroups: () => void;
}

export default function GroupRoom({
  groupId,
  selectedPickupPointId,
  onSelectPickupPoint,
  onOpenCart,
  onOpenFoodMemory,
  onBackToGroups,
}: GroupRoomProps) {
  const [group, setGroup] = useState<GroupDetail | null>(null);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [selectedRestaurantId, setSelectedRestaurantId] = useState<number | null>(null);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [cart, setCart] = useState<Cart | null>(null);
  const [budget, setBudget] = useState<BudgetSummary | null>(null);
  const [pickupPoints, setPickupPoints] = useState<PickupPoint[]>([]);
  const [history, setHistory] = useState<Order[]>([]);
  const [rewards, setRewards] = useState<RewardsResponse | null>(null);
  const [confirmCloseOpen, setConfirmCloseOpen] = useState(false);
  const [assignedByMenuId, setAssignedByMenuId] = useState<Record<number, string>>({});
  const [budgetInputRupees, setBudgetInputRupees] = useState("");
  const [budgetPeriod, setBudgetPeriod] = useState<BudgetPeriod>("WEEKLY");
  const [mealOccasion, setMealOccasion] = useState("");
  const [seasonContext, setSeasonContext] = useState("");
  const [recResult, setRecResult] = useState<RecommendationResponse | null>(null);
  const [recLoading, setRecLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadRoom = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [gData, restData, pointsData, cartData, budgetData, histData, rewardData] =
        await Promise.all([
          api.getGroupDetail(groupId),
          api.listRestaurants(),
          api.listPickupPoints(),
          api.getGroupCart(groupId),
          api.getBudget(groupId),
          api.getGroupHistory(groupId),
          api.getRewards(groupId),
        ]);
      setGroup(gData);
      setRestaurants(restData);
      setPickupPoints(pointsData);
      setCart(cartData);
      setBudget(budgetData);
      setHistory(histData);
      setRewards(rewardData);

      if (budgetData.amount_paise != null) {
        setBudgetInputRupees(String(Math.round(budgetData.amount_paise / 100)));
      }
      if (budgetData.period === "ORDER" || budgetData.period === "WEEKLY" || budgetData.period === "MONTHLY") {
        setBudgetPeriod(budgetData.period);
      } else {
        setBudgetPeriod(gData.group_type === "TEMPORARY" ? "ORDER" : "WEEKLY");
      }
      if (selectedPickupPointId == null && pointsData.length > 0) {
        onSelectPickupPoint(pointsData[0].id);
      }
      if (restData.length > 0) {
        setSelectedRestaurantId((prev) => prev ?? restData[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load group room.");
    } finally {
      setLoading(false);
    }
  }, [groupId, onSelectPickupPoint, selectedPickupPointId]);

  useEffect(() => {
    loadRoom();
  }, [loadRoom]);

  useEffect(() => {
    if (selectedRestaurantId == null) return;
    api
      .getRestaurantMenu(selectedRestaurantId)
      .then(setMenuItems)
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load menu."));
  }, [selectedRestaurantId]);

  async function handleAddItem(item: MenuItem) {
    if (!group || group.status !== "ACTIVE") return;
    setError(null);
    setNotice(null);
    setBusyAction(true);
    try {
      const assignedRaw = assignedByMenuId[item.id] || "";
      const assignedId = assignedRaw ? Number(assignedRaw) : null;
      const updated = await api.addCartItem(group.id, {
        menu_item_id: item.id,
        quantity: 1,
        assigned_member_id: assignedId,
      });
      setCart(updated);
      const updatedBudget = await api.getBudget(group.id);
      setBudget(updatedBudget);
      setNotice(`Added "${item.name}" to shared cart.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add item.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleSaveBudget() {
    if (!group) return;
    const rupees = Number(budgetInputRupees);
    if (!Number.isFinite(rupees) || rupees < 0) {
      setError("Enter a valid non-negative budget.");
      return;
    }
    setError(null);
    setNotice(null);
    setBusyAction(true);
    try {
      const res = await api.updateBudget(group.id, {
        amount_paise: Math.round(rupees * 100),
        period: budgetPeriod,
      });
      setBudget(res);
      setNotice("Group budget updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save budget.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleRequestRecommendations() {
    if (!group || group.status !== "ACTIVE") return;
    setError(null);
    setRecLoading(true);
    try {
      const res = await api.requestRecommendations(group.id, {
        meal_occasion: mealOccasion || undefined,
        season: seasonContext || undefined,
      });
      setRecResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load group recommendations.");
    } finally {
      setRecLoading(false);
    }
  }

  async function handleAddRecommendedItem(menuItemId: number, itemName: string) {
    if (!group || group.status !== "ACTIVE") return;
    setError(null);
    setNotice(null);
    setBusyAction(true);
    try {
      const updated = await api.addCartItem(group.id, {
        menu_item_id: menuItemId,
        quantity: 1,
      });
      setCart(updated);
      const updatedBudget = await api.getBudget(group.id);
      setBudget(updatedBudget);
      setNotice(`Added recommended dish "${itemName}" to shared cart.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add recommended item.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleCloseTempGroup() {
    if (!group) return;
    setError(null);
    setNotice(null);
    setBusyAction(true);
    try {
      const res = await api.closeGroup(group.id);
      setConfirmCloseOpen(false);
      setNotice(res.message);
      await loadRoom();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not close group.");
    } finally {
      setBusyAction(false);
    }
  }

  if (loading && !group) {
    return <div className="card">Loading group room...</div>;
  }

  if (!group) {
    return (
      <div className="card">
        <div className="alert alert-error">{error || "Group not found."}</div>
        <button className="btn" onClick={onBackToGroups}>
          Back to Groups
        </button>
      </div>
    );
  }

  const isClosed = group.status !== "ACTIVE";

  return (
    <div>
      <div className="page-header">
        <div>
          <div className="row-wrap" style={{ marginBottom: 6 }}>
            <h1 className="page-title">{group.name}</h1>
            <GroupTypeBadge type={group.group_type} />
            <GroupStatusBadge status={group.status} />
          </div>
          <p className="page-subtitle">
            Join Code: <span className="code-chip">{group.join_code}</span> ·{" "}
            {group.active_member_count} active member(s) · {group.completed_order_count} completed
            order(s)
          </p>
        </div>

        <div className="row-wrap">
          <button className="btn" onClick={loadRoom}>
            Refresh
          </button>
          <button className="btn" onClick={onOpenFoodMemory}>
            Food Memory
          </button>
          <button className="btn btn-primary" onClick={onOpenCart}>
            Shared Cart ({cart?.item_count ?? 0}) · {formatPaise(cart?.total_paise ?? 0)}
          </button>
          {group.group_type === "TEMPORARY" && group.status === "ACTIVE" && (
            <button
              className="btn btn-danger"
              onClick={() => setConfirmCloseOpen(true)}
              disabled={busyAction}
            >
              Close Temporary Group
            </button>
          )}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}
      {isClosed && (
        <div className="alert alert-warning">
          This {group.group_type.toLowerCase()} group is <strong>{group.status}</strong>. New members
          and new cart changes are disabled.
        </div>
      )}

      {budget && budget.warnings.length > 0 && (
        <div className="alert alert-warning">
          <strong>Budget Alert:</strong> {budget.warnings.join(" ")}
        </div>
      )}

      <div className="split-layout">
        <div>
          <div className="card" style={{ marginBottom: 18 }}>
            <div className="row-between" style={{ marginBottom: 10 }}>
              <div>
                <h2 className="card-title" style={{ margin: 0 }}>
                  Group Meal Recommendations
                </h2>
                <span className="small muted">
                  Group-centric picks respecting every active member&apos;s allergies, diet &amp; budget.
                </span>
              </div>
              <span className="badge badge-blue">
                {group.group_type === "TEMPORARY"
                  ? "Current Members Only"
                  : group.completed_order_count === 0
                  ? "Manual 1st Order"
                  : "Memory + Current Members"}
              </span>
            </div>

            {group.group_type === "PERMANENT" && group.completed_order_count === 0 ? (
              <div className="alert alert-warning" style={{ marginBottom: 0 }}>
                <strong>First Order Must Be Manually Selected:</strong> Permanent groups do not
                generate AI recommendations with 0 completed orders. Pick dishes from the seeded
                menus below and complete your first simulated checkout to seed Group Food Memory.
              </div>
            ) : (
              <div>
                <div className="row-wrap" style={{ marginBottom: 12 }}>
                  <select
                    className="select"
                    style={{ width: "auto", minWidth: 165 }}
                    value={mealOccasion}
                    onChange={(e) => setMealOccasion(e.target.value)}
                    disabled={isClosed}
                  >
                    <option value="">Meal: Auto (Local Time)</option>
                    <option value="BREAKFAST">Breakfast</option>
                    <option value="LUNCH">Lunch</option>
                    <option value="SNACKS">Snacks</option>
                    <option value="DINNER">Dinner</option>
                    <option value="LATE_NIGHT">Late Night</option>
                  </select>
                  <select
                    className="select"
                    style={{ width: "auto", minWidth: 145 }}
                    value={seasonContext}
                    onChange={(e) => setSeasonContext(e.target.value)}
                    disabled={isClosed}
                  >
                    <option value="">Season: Default</option>
                    <option value="MONSOON">Monsoon</option>
                    <option value="WINTER">Winter</option>
                    <option value="SUMMER">Summer</option>
                  </select>
                  <button
                    className="btn btn-primary"
                    onClick={handleRequestRecommendations}
                    disabled={isClosed || recLoading}
                  >
                    {recLoading ? "Scoring Group Options..." : "Get Group Recommendations"}
                  </button>
                </div>

                {recResult && recResult.status === "NOT_ENOUGH_HISTORY" && (
                  <div className="alert alert-warning" style={{ marginBottom: 0 }}>
                    {recResult.eligibility_reason || recResult.reason}
                  </div>
                )}

                {recResult && recResult.status === "NO_VALID_CANDIDATES" && (
                  <div className="alert alert-warning" style={{ marginBottom: 0 }}>
                    <strong>No Valid Candidates:</strong> {recResult.reason}
                  </div>
                )}

                {recResult && recResult.status === "READY" && (
                  <div>
                    <div className="small muted" style={{ marginBottom: 10 }}>
                      {recResult.reason} · Memory used:{" "}
                      <strong>{recResult.memory_used ? "Yes" : "No"}</strong> · Engine:{" "}
                      <strong>{recResult.engine_backend}</strong>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                      {recResult.recommendations.map((rec) => (
                        <div
                          key={rec.menu_item_id}
                          style={{
                            border: "1px solid var(--border)",
                            borderRadius: "var(--radius-sm)",
                            padding: 12,
                            background: "var(--bg)",
                          }}
                        >
                          <div className="row-between" style={{ alignItems: "flex-start" }}>
                            <div>
                              <div className="row-wrap">
                                <strong>{rec.name}</strong>
                                <span className="small muted">from {rec.restaurant_name}</span>
                                <span className="badge badge-green">
                                  {Math.round(rec.group_score * 100)}% Group Match
                                </span>
                                {rec.budget_suitable ? (
                                  <span className="badge badge-blue">Budget Fit</span>
                                ) : null}
                                {rec.repetition_penalized ? (
                                  <span className="badge badge-amber">Recent Repeat</span>
                                ) : null}
                              </div>
                              <p className="small muted" style={{ margin: "6px 0" }}>
                                {rec.explanation}
                              </p>
                              <div className="row-wrap">
                                {(rec.dietary_tags ?? []).map((tag) => (
                                  <DietaryTagBadge key={tag} tag={tag} />
                                ))}
                              </div>
                            </div>
                            <div style={{ textAlign: "right", minWidth: 140 }}>
                              <div style={{ fontWeight: 800, marginBottom: 6 }}>
                                {formatPaise(rec.price_paise)}
                              </div>
                              <button
                                className="btn btn-sm btn-primary"
                                disabled={isClosed || busyAction}
                                onClick={() => handleAddRecommendedItem(rec.menu_item_id, rec.name)}
                              >
                                + Add to Cart
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="card" style={{ marginBottom: 18 }}>
            <div className="row-between" style={{ marginBottom: 12 }}>
              <div>
                <h2 className="card-title" style={{ margin: 0 }}>
                  Seeded Demo Restaurants &amp; Menus
                </h2>
                <span className="small muted">
                  Prototype demo data only — add dishes to the shared cart below.
                </span>
              </div>
              <span className="badge badge-neutral">Prototype Menu</span>
            </div>

            <div className="row-wrap" style={{ marginBottom: 14 }}>
              {restaurants.map((r) => (
                <button
                  key={r.id}
                  className={`btn btn-sm ${selectedRestaurantId === r.id ? "btn-primary" : ""}`}
                  onClick={() => setSelectedRestaurantId(r.id)}
                >
                  {r.name} ({r.cuisine})
                </button>
              ))}
            </div>

            {menuItems.length === 0 ? (
              <p className="muted small">Select a restaurant to view its menu.</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {menuItems.map((item) => (
                  <div
                    key={item.id}
                    style={{
                      border: "1px solid var(--border)",
                      borderRadius: "var(--radius-sm)",
                      padding: 14,
                      background: "var(--bg)",
                    }}
                  >
                    <div className="row-between" style={{ alignItems: "flex-start" }}>
                      <div>
                        <div className="row-wrap" style={{ marginBottom: 4 }}>
                          <strong>{item.name}</strong>
                          <span className="badge badge-neutral">{item.category}</span>
                          {!item.is_available && <span className="badge badge-red">Unavailable</span>}
                        </div>
                        <p className="small muted" style={{ margin: "2px 0 8px" }}>
                          {item.description}
                        </p>
                        <div className="row-wrap">
                          {item.dietary_tags.map((tag) => (
                            <DietaryTagBadge key={tag} tag={tag} />
                          ))}
                        </div>
                      </div>
                      <div style={{ textAlign: "right", minWidth: 165 }}>
                        <div style={{ fontWeight: 800, fontSize: "1.05rem", marginBottom: 6 }}>
                          {formatPaise(item.price_paise)}
                        </div>
                        <select
                          className="select"
                          style={{ marginBottom: 6, padding: "5px 8px", fontSize: "0.8rem" }}
                          value={assignedByMenuId[item.id] ?? ""}
                          onChange={(e) =>
                            setAssignedByMenuId((prev) => ({
                              ...prev,
                              [item.id]: e.target.value,
                            }))
                          }
                          disabled={isClosed}
                        >
                          <option value="">Assign to: Who adds</option>
                          {group.members.map((m) => (
                            <option key={m.user_id} value={String(m.user_id)}>
                              For: {m.name}
                            </option>
                          ))}
                        </select>
                        <button
                          className="btn btn-sm btn-primary"
                          style={{ width: "100%" }}
                          disabled={isClosed || !item.is_available || busyAction}
                          onClick={() => handleAddItem(item)}
                        >
                          + Add to Shared Cart
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h2 className="card-title">Completed Order History ({history.length})</h2>
            {history.length === 0 ? (
              <p className="muted small">
                No completed orders yet.{" "}
                {group.group_type === "PERMANENT" &&
                  "The first order for a permanent group is always selected manually."}
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {history.map((ord) => (
                  <div
                    key={ord.id}
                    style={{
                      border: "1px solid var(--border)",
                      borderRadius: "var(--radius-sm)",
                      padding: 12,
                    }}
                  >
                    <div className="row-between">
                      <strong>
                        Order #{ord.id} · {formatPaise(ord.total_paise)}
                      </strong>
                      <span className="badge badge-green">Simulated Completed</span>
                    </div>
                    <div className="small muted" style={{ marginTop: 4 }}>
                      Pickup: {ord.pickup_point.name} · Placed by {ord.placed_by_name} ·{" "}
                      {formatDateTime(ord.completed_at)}
                    </div>
                    <div className="row-wrap" style={{ marginTop: 8 }}>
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

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="card">
            <h2 className="card-title">Active Members ({group.members.length})</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {group.members.map((m) => (
                <div
                  key={m.id}
                  style={{
                    padding: 10,
                    borderRadius: "var(--radius-sm)",
                    background: "var(--bg)",
                    border: "1px solid var(--border)",
                  }}
                >
                  <div className="row-between">
                    <strong>{m.name}</strong>
                    <span className="badge badge-neutral">{m.role}</span>
                  </div>
                  <div className="small muted">{m.display_name}</div>
                  <div className="row-wrap" style={{ marginTop: 6 }}>
                    {m.food_preferences.dietary_tags.map((t) => (
                      <DietaryTagBadge key={t} tag={t} />
                    ))}
                    {m.food_preferences.allergy_tags.map((a) => (
                      <span key={a} className="badge badge-red">
                        Allergy: {a}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h2 className="card-title">Common Campus Pickup Point</h2>
            <div className="field" style={{ marginBottom: 6 }}>
              <label htmlFor="pickup-select">Select Drop-off Location</label>
              <select
                id="pickup-select"
                className="select"
                value={selectedPickupPointId ?? ""}
                onChange={(e) =>
                  onSelectPickupPoint(e.target.value ? Number(e.target.value) : null)
                }
                disabled={isClosed}
              >
                {pickupPoints.map((pt) => (
                  <option key={pt.id} value={pt.id}>
                    {pt.name}
                  </option>
                ))}
              </select>
            </div>
            {selectedPickupPointId != null && (
              <p className="small muted" style={{ margin: 0 }}>
                {pickupPoints.find((p) => p.id === selectedPickupPointId)?.description}
              </p>
            )}
          </div>

          <div className="card">
            <div className="row-between" style={{ marginBottom: 8 }}>
              <h2 className="card-title" style={{ margin: 0 }}>
                Group Budget Intelligence
              </h2>
              {budget && (
                <span
                  className={`badge ${
                    budget.affordability_status === "OVER_BUDGET"
                      ? "badge-red"
                      : budget.affordability_status === "NEAR_LIMIT"
                      ? "badge-amber"
                      : budget.affordability_status === "OK"
                      ? "badge-green"
                      : "badge-neutral"
                  }`}
                >
                  {budget.affordability_status.replace(/_/g, " ")}
                </span>
              )}
            </div>

            <div className="small muted" style={{ marginBottom: 8, display: "flex", flexDirection: "column", gap: 3 }}>
              <div>
                Configured budget:{" "}
                <strong>
                  {budget?.has_budget && budget.amount_paise != null
                    ? `${formatPaise(budget.amount_paise)} (${budget.period})`
                    : "Not set"}
                </strong>
              </div>
              <div>
                Completed spend: <strong>{formatPaise(budget?.completed_spent_paise ?? 0)}</strong>{" "}
                ({budget?.completed_order_count ?? 0} order(s)) · Avg order:{" "}
                <strong>{formatPaise(budget?.average_order_paise ?? 0)}</strong>
              </div>
              <div>
                Proposed cart: <strong>{formatPaise(budget?.active_cart_paise ?? 0)}</strong>
                {budget?.has_budget && budget.remaining_with_cart_paise != null && (
                  <>
                    {" "}
                    · Remaining:{" "}
                    <strong>{formatPaise(budget.remaining_with_cart_paise)}</strong>
                  </>
                )}
              </div>
              {budget?.trend_note && <div>{budget.trend_note}</div>}
            </div>

            <div className="row-wrap">
              <input
                className="input"
                type="number"
                min="0"
                style={{ flex: 1 }}
                placeholder="Budget in ₹"
                value={budgetInputRupees}
                onChange={(e) => setBudgetInputRupees(e.target.value)}
                disabled={isClosed}
              />
              <select
                className="select"
                style={{ width: "auto" }}
                value={budgetPeriod}
                onChange={(e) => setBudgetPeriod(e.target.value as BudgetPeriod)}
                disabled={isClosed}
              >
                <option value="ORDER">Per Order</option>
                <option value="WEEKLY">Weekly</option>
                <option value="MONTHLY">Monthly</option>
              </select>
              <button
                className="btn btn-sm"
                onClick={handleSaveBudget}
                disabled={isClosed || busyAction}
              >
                Save
              </button>
            </div>
          </div>

          <div className="card">
            <div className="row-between" style={{ marginBottom: 8 }}>
              <h2 className="card-title" style={{ margin: 0 }}>
                Collective Rewards
              </h2>
              <span className="badge badge-orange">Simulated</span>
            </div>
            {rewards ? (
              <div>
                <div className="small muted" style={{ marginBottom: 10 }}>
                  <strong>
                    {rewards.achieved_count}/{rewards.total_milestones} milestones
                  </strong>{" "}
                  · <strong>{rewards.total_points} pts</strong> ({rewards.completed_order_count}{" "}
                  completed order(s))
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {rewards.milestones.map((ms) => (
                    <div
                      key={ms.id}
                      className={`milestone-card ${ms.status === "ACHIEVED" ? "achieved" : ""}`}
                    >
                      <div className="row-between" style={{ alignItems: "flex-start" }}>
                        <div>
                          <div className="row-wrap">
                            <strong className="small">{ms.title}</strong>
                            <span className="badge badge-blue">{ms.badge_label}</span>
                          </div>
                          <div className="small muted" style={{ marginTop: 2 }}>
                            {ms.description}
                          </div>
                        </div>
                        <RewardStatusBadge status={ms.status} />
                      </div>
                      <div className="progress-track">
                        <div
                          className={`progress-fill ${ms.status === "ACHIEVED" ? "achieved" : ""}`}
                          style={{ width: `${Math.min(100, ms.progress_percent)}%` }}
                        />
                      </div>
                      <div className="row-between small muted" style={{ marginTop: 4 }}>
                        <span>
                          {ms.current_value}/{ms.target_value} · {ms.points} pts
                        </span>
                        <span>
                          {ms.status === "ACHIEVED" && ms.order_id != null
                            ? `Unlocked on Order #${ms.order_id}`
                            : `${Math.round(ms.progress_percent)}%`}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
                <p className="small muted" style={{ marginBottom: 0, marginTop: 10 }}>
                  {rewards.disclaimer}
                </p>
              </div>
            ) : (
              <p className="small muted" style={{ margin: 0 }}>
                Loading milestone progress...
              </p>
            )}
          </div>

          <div className="card">
            <h2 className="card-title">Recommendation Eligibility</h2>
            <p className="small muted" style={{ margin: 0 }}>
              {group.recommendation_eligibility_reason}
            </p>
          </div>
        </div>
      </div>

      <ConfirmModal
        open={confirmCloseOpen}
        title="Close Temporary Group?"
        description={`Closing "${group.name}" disables new joins, cart edits, and recommendations. Open carts will be cancelled and no persistent Group Food Memory will be retained.`}
        confirmLabel="Close Group"
        danger
        busy={busyAction}
        onConfirm={handleCloseTempGroup}
        onCancel={() => setConfirmCloseOpen(false)}
      />
    </div>
  );
}
