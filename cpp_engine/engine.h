// Swiggy Campus Collective — C++17 Computation Engine (Stage 2)
// Pure computational logic only: no SQLite, no HTTP, no network access.
// All monetary values are integer paise (int64_t / long long).

#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace campus_collective {

struct BudgetFeasibilityResult {
    bool feasible;
    bool member_limit_feasible;
    long long candidate_total_paise;
    long long projected_total_paise;
    long long remaining_paise;
    long long per_member_paise;
    double utilization_ratio;
};

struct MemberPreferenceInput {
    long long user_id;
    std::vector<std::string> cuisine_preferences;
    std::vector<std::string> dietary_tags;
    std::vector<std::string> allergy_tags;
    std::vector<std::string> dislikes;
    long long budget_limit_paise;  // -1 when unset
};

struct MenuCandidateInput {
    long long menu_item_id;
    long long restaurant_id;
    std::string name;
    std::string restaurant_name;
    std::string cuisine;
    std::string category;
    long long price_paise;
    std::vector<std::string> dietary_tags;
    bool is_available;
    int memory_item_count;
    int memory_restaurant_count;
    double memory_cuisine_share;
    bool ordered_most_recently;
};

struct PreferenceMatchResult {
    bool is_safe;
    double compatibility_score;
    double cuisine_match_score;
    double dietary_alignment_score;
    double dislike_penalty;
    std::string exclusion_reason;
};

struct RankedCandidateResult {
    long long menu_item_id;
    double group_score;
    double preference_score;
    double budget_score;
    double meal_score;
    double memory_score;
    double repetition_penalty;
    bool budget_suitable;
    std::vector<std::string> reason_tags;
};

struct MemberLineItem {
    long long payer_member_id;
    long long unit_price_paise;
    int quantity;
};

struct MemberSplitResult {
    long long user_id;
    long long item_based_paise;
    long long equal_split_paise;
};

struct SplitSummaryResult {
    long long subtotal_paise;
    std::vector<MemberSplitResult> member_splits;
};

BudgetFeasibilityResult check_budget_feasibility(
    long long budget_paise,
    long long already_spent_paise,
    const std::vector<long long>& candidate_prices_paise,
    int active_member_count = 1,
    long long max_member_limit_paise = -1);

PreferenceMatchResult score_preference_compatibility(
    const MenuCandidateInput& candidate,
    const std::vector<MemberPreferenceInput>& members);

std::vector<RankedCandidateResult> rank_candidates(
    const std::vector<MenuCandidateInput>& candidates,
    const std::vector<MemberPreferenceInput>& members,
    long long remaining_budget_paise,
    bool has_budget,
    const std::string& meal_occasion,
    bool memory_used,
    const std::string& season_context = "",
    int max_results = 6);

SplitSummaryResult calculate_member_splits(
    const std::vector<long long>& active_member_ids,
    const std::vector<MemberLineItem>& line_items);

}  // namespace campus_collective
