import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  BudgetSummary,
  Cart as CartType,
  GroupDetail,
  Order,
  OrderPreview,
  PickupPoint,
} from "../api";
import { ConfirmModal, DietaryTagBadge, formatDateTime, formatPaise } from "../components/UiHelpers";

interface CartProps {
  groupId: number;
  selectedPickupPointId: number | null;
  onSelectPickupPoint: (id: number | null) => void;
  onBackToGroupRoom: () => void;
  onOrderCompleted: (order: Order) => Promise<void>;
  onGroupClosed?: () => Promise<void>;
}

export default function Cart({
  groupId,
  selectedPickupPointId,
  onSelectPickupPoint,
  onBackToGroupRoom,
  onOrderCompleted,
  onGroupClosed,
}: CartProps) {
  const [group, setGroup] = useState<GroupDetail | null>(null);
  const [cart, setCart] = useState<CartType | null>(null);
  const [budget, setBudget] = useState<BudgetSummary | null>(null);
  const [pickupPoints, setPickupPoints] = useState<PickupPoint[]>([]);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [completedOrder, setCompletedOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pendingRemoveId, setPendingRemoveId] = useState<number | null>(null);
  const [confirmCheckoutOpen, setConfirmCheckoutOpen] = useState(false);
  const [confirmCloseTempOpen, setConfirmCloseTempOpen] = useState(false);
  const checkoutInFlightRef = useRef(false);

  const loadCart = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [gData, cData, bData, pts] = await Promise.all([
        api.getGroupDetail(groupId),
        api.getGroupCart(groupId),
        api.getBudget(groupId),
        api.listPickupPoints(),
      ]);
      setGroup(gData);
      setCart(cData);
      setBudget(bData);
      setPickupPoints(pts);
      if (selectedPickupPointId == null && pts.length > 0) {
        onSelectPickupPoint(pts[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load shared cart.");
    } finally {
      setLoading(false);
    }
  }, [groupId, onSelectPickupPoint, selectedPickupPointId]);

  useEffect(() => {
    loadCart();
  }, [loadCart]);

  async function handleUpdateQty(itemId: number, newQty: number) {
    if (newQty < 1) {
      await handleRemove(itemId);
      return;
    }
    setBusy(true);
    setError(null);
    setPreview(null);
    try {
      const updated = await api.updateCartItem(groupId, itemId, { quantity: newQty });
      setCart(updated);
      setBudget(await api.getBudget(groupId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update quantity.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAssignMember(itemId: number, value: string) {
    setBusy(true);
    setError(null);
    setPreview(null);
    try {
      const updated = await api.updateCartItem(
        groupId,
        itemId,
        value
          ? { assigned_member_id: Number(value) }
          : { clear_assigned_member: true }
      );
      setCart(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update member assignment.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRemove(itemId: number) {
    setBusy(true);
    setError(null);
    setNotice(null);
    setPreview(null);
    try {
      const updated = await api.removeCartItem(groupId, itemId);
      setCart(updated);
      setBudget(await api.getBudget(groupId));
      setPendingRemoveId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove item.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSyncPrices() {
    setBusy(true);
    setError(null);
    setNotice(null);
    setPreview(null);
    try {
      const updated = await api.syncCartPrices(groupId);
      setCart(updated);
      setBudget(await api.getBudget(groupId));
      setNotice("Cart prices synced with latest menu prices.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to sync cart prices.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCloseTempAfterOrder() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.closeGroup(groupId);
      setConfirmCloseTempOpen(false);
      setNotice(res.message);
      await loadCart();
      if (onGroupClosed) await onGroupClosed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not close temporary group.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePreview() {
    setBusy(true);
    setError(null);
    try {
      const res = await api.previewOrder(groupId, selectedPickupPointId);
      setPreview(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate order preview.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSimulatedCheckout() {
    if (checkoutInFlightRef.current) return;
    if (selectedPickupPointId == null) {
      setError("Please select a campus pickup point.");
      return;
    }
    checkoutInFlightRef.current = true;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const order = await api.placeSimulatedOrder(groupId, selectedPickupPointId);
      setConfirmCheckoutOpen(false);
      setCompletedOrder(order);
      setPreview(null);
      await loadCart();
      await onOrderCompleted(order);
    } catch (err) {
      setConfirmCheckoutOpen(false);
      setError(err instanceof Error ? err.message : "Simulated checkout failed.");
    } finally {
      checkoutInFlightRef.current = false;
      setBusy(false);
    }
  }

  if (loading && !cart) {
    return <div className="card">Loading shared cart...</div>;
  }

  const isClosed = group ? group.status !== "ACTIVE" : false;
  const hasPriceChanges = Boolean(cart?.items.some((item) => item.price_changed));
  const hasInactiveAssignees = Boolean(
    cart?.items.some((item) => item.assigned_member_is_active === false)
  );
  const selectedPickupName =
    pickupPoints.find((p) => p.id === selectedPickupPointId)?.name ?? "Selected pickup point";
  const pendingRemoveItem = cart?.items.find((i) => i.id === pendingRemoveId) ?? null;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Shared Group Cart</h1>
          <p className="page-subtitle">
            {group ? `${group.name} (${group.group_type})` : ""} · Backend-calculated item splits &amp;
            simulated checkout
          </p>
        </div>
        <div className="row-wrap">
          <button className="btn" onClick={loadCart}>
            Refresh Cart
          </button>
          <button className="btn btn-primary" onClick={onBackToGroupRoom}>
            + Add More Items
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {hasPriceChanges && !isClosed && (
        <div className="alert alert-warning row-between" style={{ flexWrap: "wrap" }}>
          <span>
            <strong>Menu price drift detected:</strong> One or more cart items have a newer price on
            the restaurant menu. Sync prices before checkout.
          </span>
          <button className="btn btn-sm btn-primary" onClick={handleSyncPrices} disabled={busy}>
            Sync Latest Prices
          </button>
        </div>
      )}

      {hasInactiveAssignees && !isClosed && (
        <div className="alert alert-error">
          <strong>Inactive member assignment:</strong> One or more items are assigned to a member
          who is no longer active in this group. Reassign or remove them before checkout.
        </div>
      )}

      {completedOrder && (
        <div className="alert alert-success">
          <div className="row-between" style={{ flexWrap: "wrap", alignItems: "flex-start" }}>
            <div>
              <strong>Simulated Order #{completedOrder.id} Completed!</strong> Total:{" "}
              {formatPaise(completedOrder.total_paise)} · Pickup:{" "}
              {completedOrder.pickup_point.name} · Completed at{" "}
              {formatDateTime(completedOrder.completed_at)}.
              <div className="small" style={{ marginTop: 6 }}>
                Note: Local prototype simulated checkout — no real payment or Swiggy order was
                placed.
              </div>
            </div>
            {group?.group_type === "TEMPORARY" && group.status === "ACTIVE" && (
              <button
                className="btn btn-sm btn-danger"
                onClick={() => setConfirmCloseTempOpen(true)}
                disabled={busy}
              >
                Close Temporary Group Now
              </button>
            )}
          </div>
        </div>
      )}

      <div className="split-layout">
        <div className="card">
          <div className="row-between" style={{ marginBottom: 12 }}>
            <h2 className="card-title" style={{ margin: 0 }}>
              Cart Items ({cart?.item_count ?? 0})
            </h2>
            <span className="badge badge-orange">Group Total: {formatPaise(cart?.total_paise ?? 0)}</span>
          </div>

          {!cart || cart.items.length === 0 ? (
            <div>
              <p className="muted">Your shared cart is currently empty.</p>
              <button className="btn btn-primary" onClick={onBackToGroupRoom}>
                Browse Seeded Menus
              </button>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {cart.items.map((item) => (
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
                      <div className="row-wrap">
                        <strong>{item.menu_item_name}</strong>
                        <span className="small muted">from {item.restaurant_name}</span>
                      </div>
                      <div className="row-wrap" style={{ marginTop: 6 }}>
                        <span className="badge badge-blue">Added by {item.added_by_name}</span>
                        <span className="badge badge-neutral">
                          Assigned: {item.assigned_member_name ?? `${item.added_by_name} (default)`}
                        </span>
                        {item.assigned_member_is_active === false && (
                          <span className="badge badge-red">Inactive Member — Reassign</span>
                        )}
                        {item.price_changed && (
                          <span className="badge badge-amber">
                            Price Changed ({formatPaise(item.unit_price_paise)} →{" "}
                            {formatPaise(item.current_menu_price_paise ?? item.unit_price_paise)})
                          </span>
                        )}
                        {!item.is_available && (
                          <span className="badge badge-red">Unavailable</span>
                        )}
                        {item.dietary_tags.map((t) => (
                          <DietaryTagBadge key={t} tag={t} />
                        ))}
                      </div>
                    </div>

                    <div style={{ textAlign: "right" }}>
                      <div style={{ fontWeight: 800, fontSize: "1.02rem" }}>
                        {formatPaise(item.line_total_paise)}
                      </div>
                      <div className="small muted">{formatPaise(item.unit_price_paise)} each</div>
                    </div>
                  </div>

                  <hr className="divider" />

                  <div className="row-between" style={{ flexWrap: "wrap" }}>
                    <div className="row-wrap">
                      <button
                        className="btn btn-sm"
                        disabled={isClosed || busy}
                        onClick={() => handleUpdateQty(item.id, item.quantity - 1)}
                      >
                        −
                      </button>
                      <strong style={{ minWidth: 24, textAlign: "center" }}>{item.quantity}</strong>
                      <button
                        className="btn btn-sm"
                        disabled={isClosed || busy}
                        onClick={() => handleUpdateQty(item.id, item.quantity + 1)}
                      >
                        +
                      </button>

                      <select
                        className="select"
                        style={{ width: "auto", padding: "5px 9px", fontSize: "0.82rem" }}
                        value={item.assigned_member_id ? String(item.assigned_member_id) : ""}
                        onChange={(e) => handleAssignMember(item.id, e.target.value)}
                        disabled={isClosed || busy}
                      >
                        <option value="">Assigned to: {item.added_by_name} (default)</option>
                        {group?.members.map((m) => (
                          <option key={m.user_id} value={String(m.user_id)}>
                            Assigned to: {m.name}
                          </option>
                        ))}
                      </select>
                    </div>

                    <button
                      className="btn btn-sm btn-danger"
                      disabled={isClosed || busy}
                      onClick={() => setPendingRemoveId(item.id)}
                    >
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="card">
            <h2 className="card-title">Individual Contributions</h2>
            <p className="small muted" style={{ marginTop: 0 }}>
              Primary split: <strong>Item-based</strong> (assigned member or who added). Equal split
              is shown for reference.
            </p>
            {cart && cart.member_contributions.length > 0 ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                {cart.member_contributions.map((c) => (
                  <div
                    key={c.user_id}
                    style={{
                      padding: 10,
                      borderRadius: "var(--radius-sm)",
                      background: "var(--bg)",
                      border: "1px solid var(--border)",
                    }}
                  >
                    <div className="row-between">
                      <strong>{c.name}</strong>
                      <strong>{formatPaise(c.item_based_paise)}</strong>
                    </div>
                    <div className="small muted">
                      Equal split ref: {formatPaise(c.equal_split_paise)}
                    </div>
                    {c.items.length > 0 && (
                      <div className="small muted" style={{ marginTop: 4 }}>
                        {c.items.join(", ")}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="small muted">No contributions yet.</p>
            )}
          </div>

          <div className="card">
            <h2 className="card-title">Pickup &amp; Simulated Checkout</h2>
            <div className="field">
              <label htmlFor="cart-pickup">Common Campus Pickup Point</label>
              <select
                id="cart-pickup"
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

            <div className="row-between" style={{ marginBottom: 12 }}>
              <span className="muted">Total Group Bill</span>
              <span className="stat-value">{formatPaise(cart?.total_paise ?? 0)}</span>
            </div>

            {budget && budget.has_budget && (
              <div
                className={`alert ${budget.cart_exceeds_budget ? "alert-warning" : "alert-info"}`}
                style={{ marginBottom: 12 }}
              >
                <div>
                  <strong>Budget ({budget.period}):</strong> {formatPaise(budget.amount_paise ?? 0)}{" "}
                  · Remaining after cart:{" "}
                  <strong>{formatPaise(budget.remaining_with_cart_paise ?? 0)}</strong>
                </div>
                {budget.warnings.map((w, i) => (
                  <div key={i} className="small" style={{ marginTop: 4 }}>
                    {w}
                  </div>
                ))}
              </div>
            )}

            <div className="row-wrap">
              <button
                className="btn"
                style={{ flex: 1 }}
                disabled={isClosed || busy}
                onClick={handlePreview}
              >
                Preview Order
              </button>
              <button
                className="btn btn-primary"
                style={{ flex: 1 }}
                disabled={isClosed || busy || !cart || cart.items.length === 0}
                onClick={() => setConfirmCheckoutOpen(true)}
              >
                {busy ? "Processing..." : "Simulated Checkout"}
              </button>
            </div>
            <p className="small muted" style={{ marginBottom: 0, marginTop: 10 }}>
              Prototype notice: Checkout is simulated locally and does not process real payments.
            </p>
          </div>

          {preview && (
            <div className="card">
              <div className="row-between" style={{ marginBottom: 8 }}>
                <h2 className="card-title" style={{ margin: 0 }}>
                  Order Preview
                </h2>
                <span className={`badge ${preview.can_checkout ? "badge-green" : "badge-red"}`}>
                  {preview.can_checkout ? "Ready for Simulated Checkout" : "Blocked"}
                </span>
              </div>

              <div className="small muted" style={{ marginBottom: 8 }}>
                Pickup: <strong>{preview.pickup_point?.name ?? "None selected"}</strong> · Total:{" "}
                <strong>{formatPaise(preview.total_paise)}</strong>
              </div>

              {preview.validation_errors.length > 0 && (
                <div className="alert alert-error">
                  {preview.validation_errors.map((e, i) => (
                    <div key={i}>{e}</div>
                  ))}
                </div>
              )}

              {preview.budget_warnings.length > 0 && (
                <div className="alert alert-warning">
                  {preview.budget_warnings.map((w, i) => (
                    <div key={i}>{w}</div>
                  ))}
                </div>
              )}

              {preview.price_change_warnings && preview.price_change_warnings.length > 0 && (
                <div className="alert alert-warning">
                  <strong>Price Drift:</strong>
                  {preview.price_change_warnings.map((w, i) => (
                    <div key={i}>{w}</div>
                  ))}
                </div>
              )}

              {preview.dietary_warnings.length > 0 && (
                <div className="alert alert-warning">
                  <strong>Dietary &amp; Allergy Checks:</strong>
                  {preview.dietary_warnings.map((dw, i) => (
                    <div key={i}>
                      [{dw.severity}] {dw.menu_item_name}: {dw.reason}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <ConfirmModal
        open={pendingRemoveItem != null}
        title="Remove Cart Item?"
        description={
          pendingRemoveItem
            ? `Remove ${pendingRemoveItem.quantity}x "${pendingRemoveItem.menu_item_name}" from the shared group cart?`
            : ""
        }
        confirmLabel="Remove Item"
        danger
        busy={busy}
        onConfirm={() => {
          if (pendingRemoveItem) handleRemove(pendingRemoveItem.id);
        }}
        onCancel={() => setPendingRemoveId(null)}
      />

      <ConfirmModal
        open={confirmCheckoutOpen}
        title="Confirm Simulated Checkout"
        description={`Place a simulated group order totaling ${formatPaise(
          cart?.total_paise ?? 0
        )} for pickup at "${selectedPickupName}"? No real payment or Swiggy order is processed.`}
        confirmLabel="Confirm Simulated Order"
        busy={busy}
        onConfirm={handleSimulatedCheckout}
        onCancel={() => setConfirmCheckoutOpen(false)}
      />

      <ConfirmModal
        open={confirmCloseTempOpen}
        title="Close Temporary Group?"
        description={`Order #${completedOrder?.id ?? ""} is complete. Close "${
          group?.name ?? "this group"
        }" now so no further edits or joins are allowed? No persistent Group Food Memory is stored.`}
        confirmLabel="Close Group"
        danger
        busy={busy}
        onConfirm={handleCloseTempAfterOrder}
        onCancel={() => setConfirmCloseTempOpen(false)}
      />
    </div>
  );
}
