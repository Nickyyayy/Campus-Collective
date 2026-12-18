"""Pydantic v2 request and response schemas for Swiggy Campus Collective."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


GroupType = Literal["TEMPORARY", "PERMANENT"]
GroupStatus = Literal["ACTIVE", "CLOSED", "EXPIRED"]
BudgetPeriod = Literal["ORDER", "WEEKLY", "MONTHLY"]


# --- Auth & User Profiles ---

class DemoLoginRequest(BaseModel):
    username: Optional[str] = Field(default=None, description="Demo student username")
    user_id: Optional[int] = Field(default=None, description="Demo student user ID")


class FoodPreferencesOut(BaseModel):
    cuisine_preferences: list[str] = Field(default_factory=list)
    dietary_tags: list[str] = Field(default_factory=list)
    allergy_tags: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)
    updated_at: Optional[datetime] = None


class FoodPreferencesUpdate(BaseModel):
    cuisine_preferences: list[str] = Field(default_factory=list)
    dietary_tags: list[str] = Field(default_factory=list)
    allergy_tags: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)


class StudentProfileOut(BaseModel):
    campus_name: str
    year_section: Optional[str] = None
    display_name: str


class UserOut(BaseModel):
    id: int
    username: str
    name: str
    email: Optional[str] = None
    profile: Optional[StudentProfileOut] = None
    food_preferences: FoodPreferencesOut = Field(default_factory=FoodPreferencesOut)


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "demo-bearer"
    is_demo: bool = True
    user: UserOut


class DemoAccountSummary(BaseModel):
    id: int
    username: str
    name: str
    display_name: str
    campus_name: str
    year_section: Optional[str] = None
    dietary_tags: list[str] = Field(default_factory=list)
    allergy_tags: list[str] = Field(default_factory=list)


# --- Groups ---

class GroupCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    group_type: GroupType
    budget_paise: Optional[int] = Field(default=None, ge=0)
    budget_period: BudgetPeriod = "WEEKLY"


class GroupJoinRequest(BaseModel):
    join_code: str = Field(..., min_length=4, max_length=16)


class GroupMemberOut(BaseModel):
    id: int
    user_id: int
    username: str
    name: str
    display_name: str
    role: str
    is_active: bool
    joined_at: datetime
    left_at: Optional[datetime] = None
    food_preferences: FoodPreferencesOut = Field(default_factory=FoodPreferencesOut)


class GroupSummaryOut(BaseModel):
    id: int
    name: str
    group_type: GroupType
    join_code: str
    created_by: int
    status: GroupStatus
    created_at: datetime
    expires_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    active_member_count: int = 0
    completed_order_count: int = 0
    total_spent_paise: int = 0
    budget_paise: Optional[int] = None
    achieved_reward_count: int = 0
    total_rewards_count: int = 5


class GroupDetailOut(GroupSummaryOut):
    members: list[GroupMemberOut] = Field(default_factory=list)
    recommendation_eligible: bool = False
    recommendation_eligibility_reason: str = ""


class GroupCloseResponse(BaseModel):
    id: int
    name: str
    group_type: GroupType
    status: GroupStatus
    closed_at: Optional[datetime] = None
    message: str


# --- Restaurants, Menus & Pickup Points ---

class MenuItemOut(BaseModel):
    id: int
    restaurant_id: int
    restaurant_name: str
    cuisine: str
    name: str
    description: str
    category: str
    price_paise: int
    dietary_tags: list[str] = Field(default_factory=list)
    is_available: bool
    is_demo_data: bool = True


class RestaurantOut(BaseModel):
    id: int
    name: str
    cuisine: str
    description: str
    is_demo_data: bool = True
    item_count: int = 0


class PickupPointOut(BaseModel):
    id: int
    name: str
    description: str
    is_active: bool


# --- Shared Cart & Splits ---

class CartItemCreate(BaseModel):
    menu_item_id: int
    quantity: int = Field(default=1, ge=1, le=50)
    assigned_member_id: Optional[int] = None
    notes: Optional[str] = Field(default=None, max_length=240)


class CartItemUpdate(BaseModel):
    quantity: Optional[int] = Field(default=None, ge=1, le=50)
    assigned_member_id: Optional[int] = None
    clear_assigned_member: bool = False
    notes: Optional[str] = Field(default=None, max_length=240)


class CartItemOut(BaseModel):
    id: int
    cart_id: int
    menu_item_id: int
    menu_item_name: str
    restaurant_id: int
    restaurant_name: str
    dietary_tags: list[str] = Field(default_factory=list)
    is_available: bool
    added_by_user_id: int
    added_by_name: str
    assigned_member_id: Optional[int] = None
    assigned_member_name: Optional[str] = None
    quantity: int
    unit_price_paise: int
    current_menu_price_paise: Optional[int] = None
    price_changed: bool = False
    assigned_member_is_active: bool = True
    line_total_paise: int
    notes: Optional[str] = None


class MemberContributionOut(BaseModel):
    user_id: int
    name: str
    display_name: str
    item_based_paise: int
    equal_split_paise: int
    items: list[str] = Field(default_factory=list)


class CartSplitOut(BaseModel):
    group_id: int
    cart_id: int
    subtotal_paise: int
    total_paise: int
    active_member_count: int
    split_method: str = "ITEM_BASED"
    member_contributions: list[MemberContributionOut] = Field(default_factory=list)


class CartOut(BaseModel):
    id: int
    group_id: int
    status: str
    items: list[CartItemOut] = Field(default_factory=list)
    subtotal_paise: int
    total_paise: int
    item_count: int
    member_contributions: list[MemberContributionOut] = Field(default_factory=list)


# --- Budget ---

class BudgetUpdateRequest(BaseModel):
    amount_paise: int = Field(..., ge=0)
    period: BudgetPeriod = "WEEKLY"


class BudgetSummaryOut(BaseModel):
    group_id: int
    has_budget: bool
    amount_paise: Optional[int] = None
    period: Optional[str] = None
    completed_spent_paise: int = 0
    period_spent_paise: int = 0
    active_cart_paise: int = 0
    remaining_after_completed_paise: Optional[int] = None
    remaining_with_cart_paise: Optional[int] = None
    completed_order_count: int = 0
    average_order_paise: int = 0
    last_order_paise: Optional[int] = None
    spending_trend: Literal["INCREASING", "DECREASING", "STEADY", "INSUFFICIENT_DATA"] = "INSUFFICIENT_DATA"
    trend_note: str = ""
    utilization_percent: Optional[float] = None
    per_member_projected_paise: Optional[int] = None
    affordability_status: Literal["OK", "NEAR_LIMIT", "OVER_BUDGET", "UNSET"] = "UNSET"
    cart_exceeds_budget: bool = False
    warnings: list[str] = Field(default_factory=list)


# --- Orders & History ---

class DietaryWarningOut(BaseModel):
    severity: Literal["BLOCKING", "WARNING"]
    member_user_id: int
    member_name: str
    menu_item_id: int
    menu_item_name: str
    reason: str


class OrderPreviewRequest(BaseModel):
    pickup_point_id: Optional[int] = None


class OrderPreviewOut(BaseModel):
    group_id: int
    group_name: str
    group_type: GroupType
    can_checkout: bool
    is_simulated: bool = True
    pickup_point: Optional[PickupPointOut] = None
    items: list[CartItemOut] = Field(default_factory=list)
    member_contributions: list[MemberContributionOut] = Field(default_factory=list)
    subtotal_paise: int
    total_paise: int
    budget_warnings: list[str] = Field(default_factory=list)
    price_change_warnings: list[str] = Field(default_factory=list)
    dietary_warnings: list[DietaryWarningOut] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)


class OrderCreateRequest(BaseModel):
    pickup_point_id: int
    confirm_simulated_checkout: bool = True


class OrderMemberOut(BaseModel):
    user_id: int
    name: str
    display_name: str
    contribution_paise: int
    item_summary: list[str] = Field(default_factory=list)


class OrderOut(BaseModel):
    id: int
    group_id: int
    group_name: str
    group_type: GroupType
    cart_id: int
    placed_by_user_id: int
    placed_by_name: str
    status: str
    subtotal_paise: int
    total_paise: int
    pickup_point: PickupPointOut
    is_simulated: bool = True
    created_at: datetime
    completed_at: Optional[datetime] = None
    members: list[OrderMemberOut] = Field(default_factory=list)


# --- Stage 2 Intelligence Schemas ---

class CuisineSummaryOut(BaseModel):
    cuisine: str
    order_count: int
    item_count: int
    share_percent: float


class DishSummaryOut(BaseModel):
    menu_item_id: int
    name: str
    restaurant_name: str
    cuisine: str
    order_count: int
    total_quantity: int
    last_ordered_at: Optional[datetime] = None
    is_repeated: bool = False


class RestaurantSummaryOut(BaseModel):
    restaurant_id: int
    restaurant_name: str
    cuisine: str
    order_count: int
    item_count: int
    is_repeated: bool = False


class SpendingPatternOut(BaseModel):
    total_spent_paise: int = 0
    average_order_paise: int = 0
    min_order_paise: int = 0
    max_order_paise: int = 0
    last_order_paise: Optional[int] = None
    trend: Literal["INCREASING", "DECREASING", "STEADY", "INSUFFICIENT_DATA"] = "INSUFFICIENT_DATA"


class MealTimeSummaryOut(BaseModel):
    meal_time: str
    order_count: int
    share_percent: float


class RecentChoiceOut(BaseModel):
    order_id: int
    completed_at: Optional[datetime] = None
    total_paise: int
    meal_time: str
    restaurants: list[str] = Field(default_factory=list)
    dishes: list[str] = Field(default_factory=list)


class FoodMemoryOut(BaseModel):
    group_id: int
    group_type: GroupType
    status: Literal["READY", "EMPTY", "NOT_APPLICABLE_TEMPORARY", "NOT_IMPLEMENTED"]
    completed_order_count: int = 0
    memory_available: bool = False
    message: str
    favorite_cuisines: list[CuisineSummaryOut] = Field(default_factory=list)
    frequent_dishes: list[DishSummaryOut] = Field(default_factory=list)
    repeated_restaurants: list[RestaurantSummaryOut] = Field(default_factory=list)
    spending_patterns: SpendingPatternOut = Field(default_factory=SpendingPatternOut)
    common_meal_times: list[MealTimeSummaryOut] = Field(default_factory=list)
    recent_choices: list[RecentChoiceOut] = Field(default_factory=list)
    repetition_indicators: list[str] = Field(default_factory=list)
    updated_at: Optional[datetime] = None


class RecommendationRequest(BaseModel):
    meal_occasion: Optional[str] = None
    context_note: Optional[str] = None
    season: Optional[str] = None
    max_results: int = Field(default=6, ge=1, le=20)


class RecommendationItemOut(BaseModel):
    menu_item_id: int
    name: str
    restaurant_name: str
    price_paise: int
    group_score: float
    explanation: str
    cuisine: str = ""
    category: str = ""
    dietary_tags: list[str] = Field(default_factory=list)
    budget_suitable: bool = True
    repetition_penalized: bool = False


class RecommendationResponse(BaseModel):
    status: Literal["READY", "NOT_ENOUGH_HISTORY", "NO_VALID_CANDIDATES", "NOT_IMPLEMENTED"]
    eligibility_reason: Optional[str] = None
    memory_used: bool = False
    generated_at: datetime
    recommendations: list[RecommendationItemOut] = Field(default_factory=list)
    reason: str
    meal_occasion: Optional[str] = None
    engine_backend: str = "python_fallback"
    ai_provider_used: str = "none"


class RewardMilestoneOut(BaseModel):
    id: str
    title: str
    description: str
    badge_label: str
    status: Literal["LOCKED", "IN_PROGRESS", "ACHIEVED"]
    current_value: int
    target_value: int
    progress_percent: float
    points: int
    achieved_at: Optional[datetime] = None
    order_id: Optional[int] = None


class RewardsResponse(BaseModel):
    group_id: int
    status: Literal["NOT_IMPLEMENTED", "READY"]
    is_simulated: bool = True
    completed_order_count: int = 0
    achieved_count: int = 0
    total_milestones: int = 0
    total_points: int = 0
    disclaimer: str = "Simulated prototype rewards — no real monetary redemption."
    milestones: list[RewardMilestoneOut] = Field(default_factory=list)
    message: str
