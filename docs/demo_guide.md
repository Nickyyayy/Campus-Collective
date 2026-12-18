# Swiggy Campus Collective — Stage 3 Demo Guide

A step-by-step walkthrough for demonstrating **Stage 3 (Collective Ordering, Group Intelligence, Simulated Rewards & Edge-Case Hardening)** locally.

> **Prototype Disclaimer:** All restaurants, menus, pickup points, demo student accounts, checkouts, and reward milestones are **simulated local prototype data**. There is no live Swiggy integration, real payment gateway, or real monetary redemption.

---

## 1. Fresh Reset & Startup (Windows PowerShell)

### Terminal 1 — Reset/Seed Demo Data & Start Backend
```powershell
.\.venv\Scripts\Activate.ps1
python -m backend.seed --reset
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

- **Backend API:** http://localhost:8000
- **Interactive Swagger Docs:** http://localhost:8000/docs

### Terminal 2 — Start Frontend
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

- **Frontend App:** http://localhost:5173

*(To wipe everything back to a clean slate between demo runs, stop or leave running and execute `python -m backend.seed --reset` again.)*

---

## 2. Demo Student Accounts

Because demo login uses per-tab `sessionStorage`, open **2+ browser tabs** (or windows) to demo multi-user collaboration side by side:

| Username | Name | Diet | Allergies | Dislikes |
| --- | --- | --- | --- | --- |
| `aarav` | Aarav Mehta | `VEG` | None | Mushrooms |
| `diya` | Diya Nair | `VEG` | `PEANUTS` | Extra Spicy |
| `rohan` | Rohan Verma | `NON_VEG` | None | Bitter Gourd |
| `meera` | Meera Iyer | `VEGAN` | `DAIRY` | Heavy Cream |
| `kabir` | Kabir Singh | `NON_VEG` | `SHELLFISH` | Raisins |

---

## 3. Pre-Seeded Showcase Groups (Created by `--reset`)

| Join Code | Name | Type | Members | Purpose |
| --- | --- | --- | --- | --- |
| `H4CREW` | Hostel H4 Dinner Crew | `PERMANENT` | `aarav`, `diya`, `rohan` | **3 completed orders** (₹1,090 spent / ₹1,200 weekly budget). Immediately shows Group Food Memory, repetition indicators, 2nd-order recommendations, and 4/5 unlocked milestones. |
| `CSE1ST` | CSE Freshers Lunch Club | `PERMANENT` | `aarav`, `meera` | **0 completed orders** (₹500 weekly budget). Demonstrates the **manual first-order lock** (`NOT_ENOUGH_HISTORY`) and `EMPTY` Food Memory. |
| `LIBTMP` | Library Exam Night Crew | `TEMPORARY` | `diya`, `kabir`, `meera` | **Active 12h temporary meal** (₹450 per-order budget). Demonstrates immediate current-member-only recommendations with **no persistent memory**. |

---

## 4. Recommended 5-Minute Live Demo Flow

### Journey A — Permanent Group First-Order Lock -> Memory -> Recommendations -> Rewards
1. Sign in as **Aarav (`aarav`)** in Tab 1 and **Meera (`meera`)** in Tab 2.
2. Open **`CSE1ST` (CSE Freshers Lunch Club)**.
   - Show the **Manual 1st Order** warning banner (`NOT_ENOUGH_HISTORY`).
   - Open **Food Memory** — confirm status is `EMPTY`.
   - Show **Collective Rewards** — all 5 simulated milestones start `LOCKED` (`0/5`).
3. Add **Classic Masala Dosa** (assigned to Aarav) and **Dal Tadka Rice Combo** (assigned to Meera).
4. Open **Shared Cart**, check backend **item-based split** (plus equal-split reference), click **Preview Order**, then confirm **Simulated Checkout** via the in-app confirmation modal.
5. Return to **Group Room** and **Food Memory**:
   - Food Memory is now `READY` (`1 completed order`).
   - **Group Meal Recommendations** is now unlocked (`memory_used: true`).
   - **Collective Rewards** now shows **3/5 Achieved** (`First Collective Order`, `Staying Within Group Budget`, `Shared Table`).

### Journey B — Pre-Seeded History, Variety Penalty & Live Dietary Override
1. As **Aarav**, open **`H4CREW` (Hostel H4 Dinner Crew)**.
2. Show **Food Memory**: 3 completed orders, favorite cuisines, repeated dishes (*Classic Masala Dosa*, *Dal Tadka Rice Combo*), spending stats, and repetition indicators.
3. Click **Get Group Recommendations**: note how recent repeats are flagged (`Recent Repeat`) and ranked lower for variety, while keeping all active members safe.
4. Show **Collective Rewards**: `4/5 milestones` unlocked (`3 Completed Orders` achieved; `5 Completed Orders` in progress at `3/5`).
5. As **Meera** (Tab 2, `VEGAN` + `DAIRY` allergy), join `H4CREW` using join code `H4CREW`.
6. Refresh Tab 1 and re-run **Get Group Recommendations** — dairy and non-veg items are **immediately excluded**, proving history never overrides current members' safety restrictions.

### Journey C — Temporary Group Lifecycle & Budget Warning
1. As **Diya (`diya`)**, open **`LIBTMP` (Library Exam Night Crew)**.
2. Click **Get Group Recommendations** — works immediately with `memory_used: false` (no persistent memory).
3. Open **Food Memory** — confirms `NOT_APPLICABLE_TEMPORARY`.
4. Add items exceeding the `₹450` per-order budget to trigger the live **Budget Alert** banner in both Group Room and Shared Cart.
5. Complete **Simulated Checkout** — the completion banner prompts **Close Temporary Group Now**. Confirm closing; verify closed groups reject joins, cart edits, budget updates, and recommendations.

### Journey D — Cart Splitting & Safety Hardening
- In **Shared Cart**, assign a **Kung Pao Tofu (Peanut)** dish to **Diya (`PEANUTS` allergy)** and click **Preview Order** — checkout is **BLOCKED** with a `[BLOCKING]` dietary error.
- Reassign or remove (via confirmation dialog) to unblock checkout.
- If a menu item's price drifts after adding to cart, a **Sync Latest Prices** banner appears and preview blocks checkout until synced.

---

## 5. Reset & Seed CLI Reference

```powershell
# Idempotent catalog + 5 demo users only (safe to re-run)
python -m backend.seed

# Idempotently add the 3 showcase groups (H4CREW, CSE1ST, LIBTMP)
python -m backend.seed --with-demo-groups

# Destructive full reset: wipe all tables and reseed catalog + users + 3 showcase groups
python -m backend.seed --reset

# Destructive reset without showcase groups (catalog + users only)
python -m backend.seed --reset --catalog-only
```
