export type GroupType = "TEMPORARY" | "PERMANENT";
export type GroupStatus = "ACTIVE" | "CLOSED" | "EXPIRED";
export type BudgetPeriod = "ORDER" | "WEEKLY" | "MONTHLY";

export interface FoodPreferences {
  cuisine_preferences: string[];
  dietary_tags: string[];
  allergy_tags: string[];
  dislikes: string[];
  updated_at?: string | null;
}

export interface StudentProfile {
  campus_name: string;
  year_section?: string | null;
  display_name: string;
}

export interface User {
  id: number;
  username: string;
  name: string;
  email?: string | null;
  profile?: StudentProfile | null;
  food_preferences: FoodPreferences;
}

export interface DemoAccountSummary {
  id: number;
  username: string;
  name: string;
  display_name: string;
  campus_name: string;
  year_section?: string | null;
  dietary_tags: string[];
  allergy_tags: string[];
}

export interface DemoLoginResponse {
  access_token: string;
  token_type: string;
  is_demo: boolean;
  user: User;
}

export interface GroupMember {
  id: number;
  user_id: number;
  username: string;
  name: string;
  display_name: string;
  role: string;
  is_active: boolean;
  joined_at: string;
  left_at?: string | null;
  food_preferences: FoodPreferences;
}

export interface GroupSummary {
  id: number;
  name: string;
  group_type: GroupType;
  join_code: string;
  created_by: number;
  status: GroupStatus;
  created_at: string;
  expires_at?: string | null;
  closed_at?: string | null;
  active_member_count: number;
  completed_order_count: number;
  total_spent_paise: number;
  budget_paise?: number | null;
  achieved_reward_count?: number;
  total_rewards_count?: number;
}

export interface GroupDetail extends GroupSummary {
  members: GroupMember[];
  recommendation_eligible: boolean;
  recommendation_eligibility_reason: string;
}

export interface Restaurant {
  id: number;
  name: string;
  cuisine: string;
  description: string;
  is_demo_data: boolean;
  item_count: number;
}

export interface MenuItem {
  id: number;
  restaurant_id: number;
  restaurant_name: string;
  cuisine: string;
  name: string;
  description: string;
  category: string;
  price_paise: number;
  dietary_tags: string[];
  is_available: boolean;
  is_demo_data: boolean;
}

export interface PickupPoint {
  id: number;
  name: string;
  description: string;
  is_active: boolean;
}

export interface CartItem {
  id: number;
  cart_id: number;
  menu_item_id: number;
  menu_item_name: string;
  restaurant_id: number;
  restaurant_name: string;
  dietary_tags: string[];
  is_available: boolean;
  added_by_user_id: number;
  added_by_name: string;
  assigned_member_id?: number | null;
  assigned_member_name?: string | null;
  quantity: number;
  unit_price_paise: number;
  current_menu_price_paise?: number | null;
  price_changed?: boolean;
  assigned_member_is_active?: boolean;
  line_total_paise: number;
  notes?: string | null;
}

export interface MemberContribution {
  user_id: number;
  name: string;
  display_name: string;
  item_based_paise: number;
  equal_split_paise: number;
  items: string[];
}

export interface Cart {
  id: number;
  group_id: number;
  status: string;
  items: CartItem[];
  subtotal_paise: number;
  total_paise: number;
  item_count: number;
  member_contributions: MemberContribution[];
}

export interface CartSplit {
  group_id: number;
  cart_id: number;
  subtotal_paise: number;
  total_paise: number;
  active_member_count: number;
  split_method: string;
  member_contributions: MemberContribution[];
}

export interface BudgetSummary {
  group_id: number;
  has_budget: boolean;
  amount_paise?: number | null;
  period?: string | null;
  completed_spent_paise: number;
  period_spent_paise: number;
  active_cart_paise: number;
  remaining_after_completed_paise?: number | null;
  remaining_with_cart_paise?: number | null;
  completed_order_count: number;
  average_order_paise: number;
  last_order_paise?: number | null;
  spending_trend: "INCREASING" | "DECREASING" | "STEADY" | "INSUFFICIENT_DATA";
  trend_note: string;
  utilization_percent?: number | null;
  per_member_projected_paise?: number | null;
  affordability_status: "OK" | "NEAR_LIMIT" | "OVER_BUDGET" | "UNSET";
  cart_exceeds_budget: boolean;
  warnings: string[];
}

export interface DietaryWarning {
  severity: "BLOCKING" | "WARNING";
  member_user_id: number;
  member_name: string;
  menu_item_id: number;
  menu_item_name: string;
  reason: string;
}

export interface OrderPreview {
  group_id: number;
  group_name: string;
  group_type: GroupType;
  can_checkout: boolean;
  is_simulated: boolean;
  pickup_point?: PickupPoint | null;
  items: CartItem[];
  member_contributions: MemberContribution[];
  subtotal_paise: number;
  total_paise: number;
  budget_warnings: string[];
  price_change_warnings?: string[];
  dietary_warnings: DietaryWarning[];
  validation_errors: string[];
}

export interface OrderMember {
  user_id: number;
  name: string;
  display_name: string;
  contribution_paise: number;
  item_summary: string[];
}

export interface Order {
  id: number;
  group_id: number;
  group_name: string;
  group_type: GroupType;
  cart_id: number;
  placed_by_user_id: number;
  placed_by_name: string;
  status: string;
  subtotal_paise: number;
  total_paise: number;
  pickup_point: PickupPoint;
  is_simulated: boolean;
  created_at: string;
  completed_at?: string | null;
  members: OrderMember[];
}

export interface CuisineSummary {
  cuisine: string;
  order_count: number;
  item_count: number;
  share_percent: number;
}

export interface DishSummary {
  menu_item_id: number;
  name: string;
  restaurant_name: string;
  cuisine: string;
  order_count: number;
  total_quantity: number;
  last_ordered_at?: string | null;
  is_repeated: boolean;
}

export interface RestaurantSummary {
  restaurant_id: number;
  restaurant_name: string;
  cuisine: string;
  order_count: number;
  item_count: number;
  is_repeated: boolean;
}

export interface SpendingPattern {
  total_spent_paise: number;
  average_order_paise: number;
  min_order_paise: number;
  max_order_paise: number;
  last_order_paise?: number | null;
  trend: "INCREASING" | "DECREASING" | "STEADY" | "INSUFFICIENT_DATA";
}

export interface MealTimeSummary {
  meal_time: string;
  order_count: number;
  share_percent: number;
}

export interface RecentChoice {
  order_id: number;
  completed_at?: string | null;
  total_paise: number;
  meal_time: string;
  restaurants: string[];
  dishes: string[];
}

export interface FoodMemoryStatus {
  group_id: number;
  group_type: GroupType;
  status: "READY" | "EMPTY" | "NOT_APPLICABLE_TEMPORARY" | "NOT_IMPLEMENTED";
  completed_order_count: number;
  memory_available: boolean;
  message: string;
  favorite_cuisines: CuisineSummary[];
  frequent_dishes: DishSummary[];
  repeated_restaurants: RestaurantSummary[];
  spending_patterns: SpendingPattern;
  common_meal_times: MealTimeSummary[];
  recent_choices: RecentChoice[];
  repetition_indicators: string[];
  updated_at?: string | null;
}

export interface RecommendationItem {
  menu_item_id: number;
  name: string;
  restaurant_name: string;
  price_paise: number;
  group_score: number;
  explanation: string;
  cuisine?: string;
  category?: string;
  dietary_tags?: string[];
  budget_suitable?: boolean;
  repetition_penalized?: boolean;
}

export interface RecommendationResponse {
  status: "READY" | "NOT_ENOUGH_HISTORY" | "NO_VALID_CANDIDATES" | "NOT_IMPLEMENTED";
  eligibility_reason?: string | null;
  memory_used: boolean;
  generated_at: string;
  recommendations: RecommendationItem[];
  reason: string;
  meal_occasion?: string | null;
  engine_backend?: string;
  ai_provider_used?: string;
}

export interface RewardMilestone {
  id: string;
  title: string;
  description: string;
  badge_label: string;
  status: "LOCKED" | "IN_PROGRESS" | "ACHIEVED";
  current_value: number;
  target_value: number;
  progress_percent: number;
  points: number;
  achieved_at?: string | null;
  order_id?: number | null;
}

export interface RewardsResponse {
  group_id: number;
  status: "NOT_IMPLEMENTED" | "READY";
  is_simulated: boolean;
  completed_order_count: number;
  achieved_count: number;
  total_milestones: number;
  total_points: number;
  disclaimer: string;
  milestones: RewardMilestone[];
  message: string;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const SESSION_KEY = "campus_collective_demo_user_id";

export function getStoredDemoUserId(): number | null {
  const raw = sessionStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

export function setStoredDemoUserId(userId: number | null): void {
  if (userId === null) {
    sessionStorage.removeItem(SESSION_KEY);
  } else {
    sessionStorage.setItem(SESSION_KEY, String(userId));
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  const userId = getStoredDemoUserId();
  if (userId !== null) {
    headers.set("X-Demo-User-Id", String(userId));
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      }
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(message);
  }

  return (await res.json()) as T;
}

export const api = {
  listDemoAccounts: () => request<DemoAccountSummary[]>("/api/v1/users/demo-accounts"),
  demoLogin: (username: string) =>
    request<DemoLoginResponse>("/api/v1/auth/demo-login", {
      method: "POST",
      body: JSON.stringify({ username }),
    }),
  getMe: () => request<User>("/api/v1/users/me"),
  updatePreferences: (prefs: Omit<FoodPreferences, "updated_at">) =>
    request<User>("/api/v1/users/preferences", {
      method: "PUT",
      body: JSON.stringify(prefs),
    }),

  listGroups: () => request<GroupSummary[]>("/api/v1/groups"),
  createGroup: (payload: {
    name: string;
    group_type: GroupType;
    budget_paise?: number | null;
    budget_period?: BudgetPeriod;
  }) =>
    request<GroupDetail>("/api/v1/groups", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  joinGroup: (join_code: string) =>
    request<GroupDetail>("/api/v1/groups/join", {
      method: "POST",
      body: JSON.stringify({ join_code }),
    }),
  getGroupDetail: (groupId: number) => request<GroupDetail>(`/api/v1/groups/${groupId}`),
  closeGroup: (groupId: number) =>
    request<{ id: number; status: GroupStatus; message: string }>(
      `/api/v1/groups/${groupId}/close`,
      { method: "POST" }
    ),

  listRestaurants: () => request<Restaurant[]>("/api/v1/restaurants"),
  getRestaurantMenu: (restaurantId: number) =>
    request<MenuItem[]>(`/api/v1/restaurants/${restaurantId}/menu`),
  listPickupPoints: () => request<PickupPoint[]>("/api/v1/pickup-points"),

  getGroupCart: (groupId: number) => request<Cart>(`/api/v1/groups/${groupId}/cart`),
  addCartItem: (
    groupId: number,
    payload: {
      menu_item_id: number;
      quantity: number;
      assigned_member_id?: number | null;
      notes?: string | null;
    }
  ) =>
    request<Cart>(`/api/v1/groups/${groupId}/cart/items`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCartItem: (
    groupId: number,
    itemId: number,
    payload: {
      quantity?: number;
      assigned_member_id?: number | null;
      clear_assigned_member?: boolean;
      notes?: string | null;
    }
  ) =>
    request<Cart>(`/api/v1/groups/${groupId}/cart/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  removeCartItem: (groupId: number, itemId: number) =>
    request<Cart>(`/api/v1/groups/${groupId}/cart/items/${itemId}`, {
      method: "DELETE",
    }),
  getCartSplit: (groupId: number) => request<CartSplit>(`/api/v1/groups/${groupId}/cart/split`),
  syncCartPrices: (groupId: number) =>
    request<Cart>(`/api/v1/groups/${groupId}/cart/sync-prices`, {
      method: "POST",
    }),

  getBudget: (groupId: number) => request<BudgetSummary>(`/api/v1/groups/${groupId}/budget`),
  updateBudget: (groupId: number, payload: { amount_paise: number; period: BudgetPeriod }) =>
    request<BudgetSummary>(`/api/v1/groups/${groupId}/budget`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  previewOrder: (groupId: number, pickup_point_id?: number | null) =>
    request<OrderPreview>(`/api/v1/groups/${groupId}/orders/preview`, {
      method: "POST",
      body: JSON.stringify({ pickup_point_id: pickup_point_id ?? null }),
    }),
  placeSimulatedOrder: (groupId: number, pickup_point_id: number) =>
    request<Order>(`/api/v1/groups/${groupId}/orders`, {
      method: "POST",
      body: JSON.stringify({ pickup_point_id, confirm_simulated_checkout: true }),
    }),
  getGroupHistory: (groupId: number) => request<Order[]>(`/api/v1/groups/${groupId}/history`),
  getRecentOrders: () => request<Order[]>("/api/v1/orders/recent"),

  getFoodMemory: (groupId: number) =>
    request<FoodMemoryStatus>(`/api/v1/groups/${groupId}/food-memory`),
  requestRecommendations: (
    groupId: number,
    payload?: {
      meal_occasion?: string;
      season?: string;
      context_note?: string;
      max_results?: number;
    }
  ) =>
    request<RecommendationResponse>(`/api/v1/groups/${groupId}/recommendations`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),
  getRewards: (groupId: number) => request<RewardsResponse>(`/api/v1/groups/${groupId}/rewards`),
};
