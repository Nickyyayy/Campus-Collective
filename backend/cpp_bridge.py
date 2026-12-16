"""Bridge between FastAPI backend and the compiled C++17 pybind11 extension (campus_engine).

When the compiled `campus_engine` extension is present, all computational calls route
directly to C++17. If the extension is not compiled on the current environment, this
module transparently exposes a 100%-parity Python fallback and reports
`ENGINE_BACKEND = "python_fallback"` honestly.
"""

from dataclasses import dataclass, field
from typing import Any

try:
    import campus_engine as _cpp  # type: ignore[import-not-found]

    CPP_AVAILABLE = True
    ENGINE_BACKEND = "cpp_pybind11"
except ImportError:
    _cpp = None
    CPP_AVAILABLE = False
    ENGINE_BACKEND = "python_fallback"


@dataclass
class BudgetFeasibility:
    feasible: bool
    member_limit_feasible: bool
    candidate_total_paise: int
    projected_total_paise: int
    remaining_paise: int
    per_member_paise: int
    utilization_ratio: float


@dataclass
class MemberPreferenceData:
    user_id: int
    cuisine_preferences: list[str] = field(default_factory=list)
    dietary_tags: list[str] = field(default_factory=list)
    allergy_tags: list[str] = field(default_factory=list)
    dislikes: list[str] = field(default_factory=list)
    budget_limit_paise: int = -1


@dataclass
class MenuCandidateData:
    menu_item_id: int
    restaurant_id: int
    name: str
    restaurant_name: str
    cuisine: str
    category: str
    price_paise: int
    dietary_tags: list[str] = field(default_factory=list)
    is_available: bool = True
    memory_item_count: int = 0
    memory_restaurant_count: int = 0
    memory_cuisine_share: float = 0.0
    ordered_most_recently: bool = False


@dataclass
class PreferenceMatch:
    is_safe: bool
    compatibility_score: float
    cuisine_match_score: float
    dietary_alignment_score: float
    dislike_penalty: float
    exclusion_reason: str = ""


@dataclass
class RankedCandidate:
    menu_item_id: int
    group_score: float
    preference_score: float
    budget_score: float
    meal_score: float
    memory_score: float
    repetition_penalty: float
    budget_suitable: bool
    reason_tags: list[str] = field(default_factory=list)


@dataclass
class LineItemData:
    payer_member_id: int
    unit_price_paise: int
    quantity: int


@dataclass
class MemberSplitData:
    user_id: int
    item_based_paise: int
    equal_split_paise: int


@dataclass
class SplitSummary:
    subtotal_paise: int
    member_splits: list[MemberSplitData] = field(default_factory=list)


def _clamp_unit(value: float) -> float:
    return max(0.0, min(1.0, value))


def _round_score(value: float) -> float:
    return round(_clamp_unit(value), 3)


def _compute_meal_occasion_score_py(
    candidate: MenuCandidateData,
    meal_occasion: str,
    season_context: str = "",
) -> float:
    meal = meal_occasion.upper()
    cat = candidate.category.upper()
    name = candidate.name.upper()
    score = 0.55

    if meal == "BREAKFAST":
        if cat in ("BREAKFAST", "DOSA"):
            score = 0.95
        elif cat in ("WRAPS", "ROLLS", "SALADS"):
            score = 0.72
        elif cat in ("BIRYANI", "PIZZA"):
            score = 0.30
    elif meal == "LUNCH":
        if cat in ("BOWLS", "COMBOS", "BIRYANI", "MAINS"):
            score = 0.95
        elif cat in ("DOSA", "NOODLES", "WRAPS", "ROLLS"):
            score = 0.78
        elif cat == "SIDES":
            score = 0.45
    elif meal == "SNACKS":
        if cat in ("STARTERS", "SIDES", "ROLLS", "WRAPS", "DOSA"):
            score = 0.94
        elif cat in ("SALADS", "BURGERS"):
            score = 0.75
        elif cat == "BIRYANI":
            score = 0.42
    elif meal == "DINNER":
        if cat in ("BOWLS", "MAINS", "BIRYANI", "NOODLES", "PIZZA", "BURGERS"):
            score = 0.94
        elif cat in ("COMBOS", "ROLLS", "WRAPS"):
            score = 0.78
    elif meal == "LATE_NIGHT":
        if cat in ("WRAPS", "ROLLS", "NOODLES", "BURGERS", "PIZZA", "SIDES"):
            score = 0.95
        elif cat in ("STARTERS", "BOWLS"):
            score = 0.72

    season = season_context.upper()
    if season:
        if season in ("MONSOON", "WINTER"):
            if cat in ("NOODLES", "BIRYANI", "BOWLS", "DOSA") or "HOT" in name or "MASALA" in name:
                score += 0.06
        elif season == "SUMMER":
            if cat in ("SALADS", "WRAPS") or "CURD" in name:
                score += 0.06

    return _clamp_unit(score)


def check_budget_feasibility(
    budget_paise: int,
    already_spent_paise: int,
    candidate_prices_paise: list[int],
    active_member_count: int = 1,
    max_member_limit_paise: int = -1,
    *,
    force_fallback: bool = False,
) -> BudgetFeasibility:
    if CPP_AVAILABLE and not force_fallback:
        res = _cpp.check_budget_feasibility(
            int(budget_paise),
            int(already_spent_paise),
            [int(p) for p in candidate_prices_paise],
            int(active_member_count),
            int(max_member_limit_paise),
        )
        return BudgetFeasibility(
            feasible=bool(res.feasible),
            member_limit_feasible=bool(res.member_limit_feasible),
            candidate_total_paise=int(res.candidate_total_paise),
            projected_total_paise=int(res.projected_total_paise),
            remaining_paise=int(res.remaining_paise),
            per_member_paise=int(res.per_member_paise),
            utilization_ratio=float(res.utilization_ratio),
        )

    candidate_total = sum(int(p) for p in candidate_prices_paise if int(p) > 0)
    safe_spent = max(0, int(already_spent_paise))
    projected = safe_spent + candidate_total
    member_divisor = active_member_count if active_member_count > 0 else 1
    per_member = candidate_total // member_divisor

    member_ok = True
    if max_member_limit_paise >= 0:
        member_ok = per_member <= max_member_limit_paise

    if budget_paise < 0:
        return BudgetFeasibility(
            feasible=True,
            member_limit_feasible=member_ok,
            candidate_total_paise=candidate_total,
            projected_total_paise=projected,
            remaining_paise=0,
            per_member_paise=per_member,
            utilization_ratio=0.0,
        )

    remaining = int(budget_paise) - projected
    feasible = (projected <= int(budget_paise)) and member_ok
    if budget_paise > 0:
        util = projected / float(budget_paise)
    elif projected > 0:
        util = 1.0
    else:
        util = 0.0

    return BudgetFeasibility(
        feasible=feasible,
        member_limit_feasible=member_ok,
        candidate_total_paise=candidate_total,
        projected_total_paise=projected,
        remaining_paise=remaining,
        per_member_paise=per_member,
        utilization_ratio=round(util, 3),
    )


def _to_cpp_member(m: MemberPreferenceData) -> Any:
    obj = _cpp.MemberPreferenceInput()
    obj.user_id = int(m.user_id)
    obj.cuisine_preferences = list(m.cuisine_preferences)
    obj.dietary_tags = list(m.dietary_tags)
    obj.allergy_tags = list(m.allergy_tags)
    obj.dislikes = list(m.dislikes)
    obj.budget_limit_paise = int(m.budget_limit_paise)
    return obj


def _to_cpp_candidate(c: MenuCandidateData) -> Any:
    obj = _cpp.MenuCandidateInput()
    obj.menu_item_id = int(c.menu_item_id)
    obj.restaurant_id = int(c.restaurant_id)
    obj.name = c.name
    obj.restaurant_name = c.restaurant_name
    obj.cuisine = c.cuisine
    obj.category = c.category
    obj.price_paise = int(c.price_paise)
    obj.dietary_tags = list(c.dietary_tags)
    obj.is_available = bool(c.is_available)
    obj.memory_item_count = int(c.memory_item_count)
    obj.memory_restaurant_count = int(c.memory_restaurant_count)
    obj.memory_cuisine_share = float(c.memory_cuisine_share)
    obj.ordered_most_recently = bool(c.ordered_most_recently)
    return obj


def score_preference_compatibility(
    candidate: MenuCandidateData,
    members: list[MemberPreferenceData],
    *,
    force_fallback: bool = False,
) -> PreferenceMatch:
    if CPP_AVAILABLE and not force_fallback:
        res = _cpp.score_preference_compatibility(
            _to_cpp_candidate(candidate),
            [_to_cpp_member(m) for m in members],
        )
        return PreferenceMatch(
            is_safe=bool(res.is_safe),
            compatibility_score=float(res.compatibility_score),
            cuisine_match_score=float(res.cuisine_match_score),
            dietary_alignment_score=float(res.dietary_alignment_score),
            dislike_penalty=float(res.dislike_penalty),
            exclusion_reason=str(res.exclusion_reason),
        )

    if not candidate.is_available:
        return PreferenceMatch(False, 0.0, 0.0, 0.0, 0.0, "Item is currently unavailable")

    item_tags = {t.upper() for t in candidate.dietary_tags}
    item_name_upper = candidate.name.upper()
    item_name_lower = candidate.name.lower()
    item_cat_lower = candidate.category.lower()
    item_cuisine_lower = candidate.cuisine.lower()

    if not members:
        return PreferenceMatch(True, 0.5, 0.5, 0.5, 0.0, "")

    cuisine_matches = 0
    dietary_alignments = 0
    dislike_hits = 0

    for m in members:
        for allergy_raw in m.allergy_tags:
            allergy = allergy_raw.strip().upper()
            if not allergy:
                continue
            if f"CONTAINS_{allergy}" in item_tags or allergy in item_tags:
                return PreferenceMatch(
                    False, 0.0, 0.0, 0.0, 0.0, f"Excluded by member allergy: {allergy}"
                )
            if allergy == "PEANUTS" and (
                "CONTAINS_PEANUT" in item_tags or "PEANUT" in item_name_upper
            ):
                return PreferenceMatch(
                    False, 0.0, 0.0, 0.0, 0.0, "Excluded by member allergy: PEANUTS"
                )

        member_diet = {d.strip().upper() for d in m.dietary_tags if d.strip()}
        if "VEGAN" in member_diet and (
            "NON_VEG" in item_tags or "CONTAINS_DAIRY" in item_tags or "CONTAINS_EGG" in item_tags
        ):
            return PreferenceMatch(False, 0.0, 0.0, 0.0, 0.0, "Excluded by active VEGAN restriction")
        if "VEG" in member_diet and "NON_VEG" in item_tags:
            return PreferenceMatch(False, 0.0, 0.0, 0.0, 0.0, "Excluded by active VEG restriction")
        if "GLUTEN_FREE" in member_diet and "GLUTEN_FREE" not in item_tags:
            return PreferenceMatch(
                False, 0.0, 0.0, 0.0, 0.0, "Excluded by active GLUTEN_FREE restriction"
            )

        if any(c.strip().lower() == item_cuisine_lower for c in m.cuisine_preferences):
            cuisine_matches += 1

        if "VEGAN" in member_diet and "VEGAN" in item_tags:
            dietary_alignments += 1
        elif "VEG" in member_diet and "VEG" in item_tags:
            dietary_alignments += 1
        elif "VEG" not in member_diet and "VEGAN" not in member_diet:
            dietary_alignments += 1

        for dis_raw in m.dislikes:
            dis = dis_raw.strip().lower()
            if dis and (dis in item_name_lower or dis in item_cat_lower):
                dislike_hits += 1
                break

    member_count = float(len(members))
    cuisine_score = cuisine_matches / member_count
    dietary_score = dietary_alignments / member_count
    dislike_penalty = _clamp_unit((dislike_hits / member_count) * 0.45)
    compat = _clamp_unit(0.55 * cuisine_score + 0.45 * dietary_score - dislike_penalty)

    return PreferenceMatch(
        is_safe=True,
        compatibility_score=_round_score(compat),
        cuisine_match_score=_round_score(cuisine_score),
        dietary_alignment_score=_round_score(dietary_score),
        dislike_penalty=_round_score(dislike_penalty),
        exclusion_reason="",
    )


def rank_candidates(
    candidates: list[MenuCandidateData],
    members: list[MemberPreferenceData],
    remaining_budget_paise: int,
    has_budget: bool,
    meal_occasion: str,
    memory_used: bool,
    season_context: str = "",
    max_results: int = 6,
    *,
    force_fallback: bool = False,
) -> list[RankedCandidate]:
    if CPP_AVAILABLE and not force_fallback:
        res_list = _cpp.rank_candidates(
            [_to_cpp_candidate(c) for c in candidates],
            [_to_cpp_member(m) for m in members],
            int(remaining_budget_paise),
            bool(has_budget),
            str(meal_occasion),
            bool(memory_used),
            str(season_context),
            int(max_results),
        )
        return [
            RankedCandidate(
                menu_item_id=int(r.menu_item_id),
                group_score=float(r.group_score),
                preference_score=float(r.preference_score),
                budget_score=float(r.budget_score),
                meal_score=float(r.meal_score),
                memory_score=float(r.memory_score),
                repetition_penalty=float(r.repetition_penalty),
                budget_suitable=bool(r.budget_suitable),
                reason_tags=list(r.reason_tags),
            )
            for r in res_list
        ]

    if not candidates or max_results <= 0:
        return []

    member_limits = [m.budget_limit_paise for m in members if m.budget_limit_paise >= 0]
    min_member_limit = min(member_limits) if member_limits else -1
    member_count = len(members) if members else 1

    ranked: list[RankedCandidate] = []
    for c in candidates:
        pref = score_preference_compatibility(c, members, force_fallback=True)
        if not pref.is_safe:
            continue

        if has_budget:
            if remaining_budget_paise <= 0 and c.price_paise > 0:
                continue
            if c.price_paise > remaining_budget_paise:
                continue

        bf = check_budget_feasibility(
            remaining_budget_paise if has_budget else -1,
            0,
            [c.price_paise],
            member_count,
            min_member_limit,
            force_fallback=True,
        )
        if not bf.feasible:
            continue

        if has_budget:
            if remaining_budget_paise == 0:
                budget_score = 1.0 if c.price_paise == 0 else 0.0
            else:
                ratio = c.price_paise / float(remaining_budget_paise)
                if ratio <= 0.55:
                    budget_score = 0.96
                elif ratio <= 0.80:
                    budget_score = 0.82
                else:
                    budget_score = 0.62
        else:
            excess = float(c.price_paise - 10000) if c.price_paise > 10000 else 0.0
            budget_score = _clamp_unit(0.95 - min(0.45, excess / 30000.0))

        meal_score = _compute_meal_occasion_score_py(c, meal_occasion, season_context)

        memory_score = 0.0
        rep_penalty = 0.0
        if memory_used:
            cuisine_boost = min(0.55, c.memory_cuisine_share * 1.1)
            rest_boost = 0.25 if c.memory_restaurant_count > 0 else 0.0
            novelty_bonus = 0.15 if (c.memory_restaurant_count >= 1 and c.memory_item_count == 0) else 0.0
            memory_score = _clamp_unit(0.35 + cuisine_boost + rest_boost + novelty_bonus)

            if c.ordered_most_recently:
                rep_penalty += 0.30
            if c.memory_item_count >= 2:
                rep_penalty += min(0.25, 0.08 * c.memory_item_count)
            elif c.memory_item_count == 1:
                rep_penalty += 0.10
            rep_penalty = _clamp_unit(rep_penalty)

        if memory_used:
            mem_net = _clamp_unit(memory_score - rep_penalty)
            composite = (
                0.38 * pref.compatibility_score
                + 0.24 * budget_score
                + 0.18 * meal_score
                + 0.20 * mem_net
            )
        else:
            composite = (
                0.48 * pref.compatibility_score
                + 0.30 * budget_score
                + 0.22 * meal_score
            )

        reasons: list[str] = []
        if pref.cuisine_match_score >= 0.5:
            reasons.append("CUISINE_MATCH")
        if pref.dietary_alignment_score >= 0.99:
            reasons.append("ALL_MEMBERS_DIET_SAFE")
        if budget_score >= 0.80:
            reasons.append("BUDGET_FRIENDLY")
        if meal_score >= 0.80:
            reasons.append("MEAL_TIMING_FIT")
        if memory_used and c.memory_cuisine_share > 0.0 and rep_penalty < 0.20:
            reasons.append("GROUP_FAVORITE_CUISINE")
        if memory_used and c.memory_item_count == 0 and c.memory_cuisine_share > 0.0:
            reasons.append("FRESH_VARIETY")
        if rep_penalty >= 0.20:
            reasons.append("REPETITION_PENALIZED")

        ranked.append(
            RankedCandidate(
                menu_item_id=c.menu_item_id,
                group_score=_round_score(composite),
                preference_score=_round_score(pref.compatibility_score),
                budget_score=_round_score(budget_score),
                meal_score=_round_score(meal_score),
                memory_score=_round_score(memory_score),
                repetition_penalty=_round_score(rep_penalty),
                budget_suitable=bf.feasible,
                reason_tags=reasons,
            )
        )

    ranked.sort(key=lambda r: (-r.group_score, r.menu_item_id))
    return ranked[:max_results]


def calculate_member_splits(
    active_member_ids: list[int],
    line_items: list[LineItemData],
    *,
    force_fallback: bool = False,
) -> SplitSummary:
    if CPP_AVAILABLE and not force_fallback:
        cpp_items = []
        for li in line_items:
            obj = _cpp.MemberLineItem()
            obj.payer_member_id = int(li.payer_member_id)
            obj.unit_price_paise = int(li.unit_price_paise)
            obj.quantity = int(li.quantity)
            cpp_items.append(obj)
        res = _cpp.calculate_member_splits([int(uid) for uid in active_member_ids], cpp_items)
        return SplitSummary(
            subtotal_paise=int(res.subtotal_paise),
            member_splits=[
                MemberSplitData(
                    user_id=int(ms.user_id),
                    item_based_paise=int(ms.item_based_paise),
                    equal_split_paise=int(ms.equal_split_paise),
                )
                for ms in res.member_splits
            ],
        )

    ordered_ids: list[int] = []
    item_totals: dict[int, int] = {}
    for uid in active_member_ids:
        if uid not in item_totals:
            ordered_ids.append(uid)
            item_totals[uid] = 0

    subtotal = 0
    for li in line_items:
        if li.quantity <= 0 or li.unit_price_paise < 0:
            continue
        line_total = int(li.unit_price_paise) * int(li.quantity)
        subtotal += line_total
        if li.payer_member_id not in item_totals:
            ordered_ids.append(li.payer_member_id)
            item_totals[li.payer_member_id] = 0
        item_totals[li.payer_member_id] += line_total

    equal_totals: dict[int, int] = {}
    if active_member_ids and subtotal > 0:
        base_share, remainder = divmod(subtotal, len(active_member_ids))
        for idx, uid in enumerate(active_member_ids):
            equal_totals[uid] = base_share + (1 if idx < remainder else 0)

    splits = [
        MemberSplitData(
            user_id=uid,
            item_based_paise=item_totals[uid],
            equal_split_paise=equal_totals.get(uid, 0),
        )
        for uid in ordered_ids
    ]
    return SplitSummary(subtotal_paise=subtotal, member_splits=splits)
