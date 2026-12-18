import { useCallback, useEffect, useState } from "react";
import {
  api,
  getStoredDemoUserId,
  GroupSummary,
  Order,
  setStoredDemoUserId,
  User,
} from "./api";
import DemoLogin from "./components/DemoLogin";
import Cart from "./pages/Cart";
import Dashboard from "./pages/Dashboard";
import FoodMemory from "./pages/FoodMemory";
import GroupRoom from "./pages/GroupRoom";
import Groups from "./pages/Groups";

type Screen = "dashboard" | "groups" | "group-room" | "cart" | "food-memory";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [screen, setScreen] = useState<Screen>("dashboard");
  const [groups, setGroups] = useState<GroupSummary[]>([]);
  const [recentOrders, setRecentOrders] = useState<Order[]>([]);
  const [activeGroupId, setActiveGroupId] = useState<number | null>(null);
  const [selectedPickupPointId, setSelectedPickupPointId] = useState<number | null>(null);
  const [booting, setBooting] = useState(true);

  const loadWorkspaceData = useCallback(async () => {
    const [gList, orders] = await Promise.all([api.listGroups(), api.getRecentOrders()]);
    setGroups(gList);
    setRecentOrders(orders);
    setActiveGroupId((prev) => {
      if (prev && gList.some((g) => g.id === prev)) return prev;
      return gList[0]?.id ?? null;
    });
  }, []);

  useEffect(() => {
    const existingId = getStoredDemoUserId();
    if (!existingId) {
      setBooting(false);
      return;
    }
    api
      .getMe()
      .then(async (u) => {
        setUser(u);
        await loadWorkspaceData();
      })
      .catch(() => {
        setStoredDemoUserId(null);
      })
      .finally(() => setBooting(false));
  }, [loadWorkspaceData]);

  async function handleLoggedIn(loggedUser: User) {
    setStoredDemoUserId(loggedUser.id);
    setUser(loggedUser);
    setScreen("dashboard");
    await loadWorkspaceData();
  }

  function handleLogout() {
    setStoredDemoUserId(null);
    setUser(null);
    setGroups([]);
    setRecentOrders([]);
    setActiveGroupId(null);
    setSelectedPickupPointId(null);
    setScreen("dashboard");
  }

  function handleOpenGroup(groupId: number) {
    setActiveGroupId(groupId);
    setScreen("group-room");
  }

  return (
    <div className="app-shell">
      <div className="proto-banner">
        LOCAL PROTOTYPE (STAGE 3) — Seeded restaurants, demo accounts, Group Intelligence, simulated checkout &amp; simulated rewards
      </div>

      {user && (
        <header className="topbar">
          <div className="topbar-inner">
            <div className="brand-lockup" onClick={() => setScreen("dashboard")}>
              <div className="brand-badge">SC</div>
              <div>
                <div className="brand-title">Swiggy Campus Collective</div>
                <div className="brand-sub">Stage 3 · Intelligence &amp; Simulated Rewards</div>
              </div>
            </div>

            <nav className="nav-links">
              <button
                className={`nav-btn ${screen === "dashboard" ? "active" : ""}`}
                onClick={() => setScreen("dashboard")}
              >
                Dashboard
              </button>
              <button
                className={`nav-btn ${screen === "groups" ? "active" : ""}`}
                onClick={() => setScreen("groups")}
              >
                Groups
              </button>
              <button
                className={`nav-btn ${screen === "group-room" ? "active" : ""}`}
                disabled={activeGroupId == null}
                onClick={() => setScreen("group-room")}
              >
                Group Room
              </button>
              <button
                className={`nav-btn ${screen === "cart" ? "active" : ""}`}
                disabled={activeGroupId == null}
                onClick={() => setScreen("cart")}
              >
                Shared Cart
              </button>
              <button
                className={`nav-btn ${screen === "food-memory" ? "active" : ""}`}
                onClick={() => setScreen("food-memory")}
              >
                Food Memory
              </button>
            </nav>

            <div className="user-pill">
              <span>
                <strong>{user.name}</strong> (@{user.username})
              </span>
              <button className="btn btn-sm" onClick={handleLogout}>
                Switch Demo User
              </button>
            </div>
          </div>
        </header>
      )}

      <main className="main-container">
        {booting ? (
          <div className="card">Loading local prototype session...</div>
        ) : !user ? (
          <DemoLogin onLoggedIn={handleLoggedIn} />
        ) : screen === "dashboard" ? (
          <Dashboard
            user={user}
            groups={groups}
            recentOrders={recentOrders}
            onRefreshAll={loadWorkspaceData}
            onUserUpdated={setUser}
            onOpenGroup={handleOpenGroup}
            onGoToGroups={() => setScreen("groups")}
          />
        ) : screen === "groups" ? (
          <Groups
            groups={groups}
            onRefreshGroups={loadWorkspaceData}
            onOpenGroup={handleOpenGroup}
          />
        ) : screen === "group-room" && activeGroupId != null ? (
          <GroupRoom
            groupId={activeGroupId}
            selectedPickupPointId={selectedPickupPointId}
            onSelectPickupPoint={setSelectedPickupPointId}
            onOpenCart={() => setScreen("cart")}
            onOpenFoodMemory={() => setScreen("food-memory")}
            onBackToGroups={() => setScreen("groups")}
          />
        ) : screen === "cart" && activeGroupId != null ? (
          <Cart
            groupId={activeGroupId}
            selectedPickupPointId={selectedPickupPointId}
            onSelectPickupPoint={setSelectedPickupPointId}
            onBackToGroupRoom={() => setScreen("group-room")}
            onOrderCompleted={async () => {
              await loadWorkspaceData();
            }}
            onGroupClosed={async () => {
              await loadWorkspaceData();
            }}
          />
        ) : (
          <FoodMemory
            groupId={activeGroupId}
            onGoToGroups={() => setScreen("groups")}
          />
        )}
      </main>
    </div>
  );
}
