// Standalone C++17 unit tests for campus_collective::engine (edge cases)

#include <cassert>
#include <iostream>
#include <vector>

#include "engine.h"

using namespace campus_collective;

int main() {
    // 1. Budget feasibility: exact budget total & zero budget & empty list
    BudgetFeasibilityResult exact = check_budget_feasibility(30000, 10000, {12000, 8000}, 2, -1);
    assert(exact.feasible == true);
    assert(exact.remaining_paise == 0);
    assert(exact.projected_total_paise == 30000);
    assert(exact.per_member_paise == 10000);

    BudgetFeasibilityResult zero_budget = check_budget_feasibility(0, 0, {5000}, 1, -1);
    assert(zero_budget.feasible == false);
    assert(zero_budget.remaining_paise == -5000);

    BudgetFeasibilityResult empty_cand = check_budget_feasibility(10000, 2500, {}, 0, -1);
    assert(empty_cand.feasible == true);
    assert(empty_cand.candidate_total_paise == 0);
    assert(empty_cand.remaining_paise == 7500);

    // 2. Hard allergy exclusion & dietary restriction enforcement
    MemberPreferenceInput diya;
    diya.user_id = 2;
    diya.cuisine_preferences = {"Pan-Asian"};
    diya.dietary_tags = {"VEG"};
    diya.allergy_tags = {"PEANUTS"};
    diya.budget_limit_paise = -1;

    MenuCandidateInput kung_pao;
    kung_pao.menu_item_id = 11;
    kung_pao.restaurant_id = 3;
    kung_pao.name = "Kung Pao Tofu (Peanut)";
    kung_pao.restaurant_name = "Wok & Bowl Hub";
    kung_pao.cuisine = "Pan-Asian";
    kung_pao.category = "Mains";
    kung_pao.price_paise = 15500;
    kung_pao.dietary_tags = {"VEG", "VEGAN", "CONTAINS_PEANUTS"};
    kung_pao.is_available = true;
    kung_pao.memory_item_count = 3;
    kung_pao.memory_restaurant_count = 3;
    kung_pao.memory_cuisine_share = 0.8;
    kung_pao.ordered_most_recently = false;

    PreferenceMatchResult unsafe_match = score_preference_compatibility(kung_pao, {diya});
    assert(unsafe_match.is_safe == false);

    // 3. Ranking & repetition penalty
    MenuCandidateInput dosa;
    dosa.menu_item_id = 6;
    dosa.restaurant_id = 2;
    dosa.name = "Classic Masala Dosa";
    dosa.restaurant_name = "Dosa & Co. Express";
    dosa.cuisine = "South Indian";
    dosa.category = "Dosa";
    dosa.price_paise = 9500;
    dosa.dietary_tags = {"VEG", "VEGAN", "GLUTEN_FREE"};
    dosa.is_available = true;
    dosa.memory_item_count = 2;
    dosa.memory_restaurant_count = 2;
    dosa.memory_cuisine_share = 0.5;
    dosa.ordered_most_recently = true;

    MenuCandidateInput idli;
    idli.menu_item_id = 7;
    idli.restaurant_id = 2;
    idli.name = "Idli Sambar Plate (3 pcs)";
    idli.restaurant_name = "Dosa & Co. Express";
    idli.cuisine = "South Indian";
    idli.category = "Breakfast";
    idli.price_paise = 7000;
    idli.dietary_tags = {"VEG", "VEGAN", "GLUTEN_FREE"};
    idli.is_available = true;
    idli.memory_item_count = 0;
    idli.memory_restaurant_count = 2;
    idli.memory_cuisine_share = 0.5;
    idli.ordered_most_recently = false;

    std::vector<RankedCandidateResult> ranked = rank_candidates(
        {kung_pao, dosa, idli}, {diya}, 12000, true, "BREAKFAST", true, "", 5);
    assert(ranked.size() == 2);  // kung_pao excluded by peanut allergy
    assert(ranked[0].menu_item_id == 7);  // idli wins due to freshness + breakfast fit + no repeat penalty

    // 4. Empty candidate list & empty group
    std::vector<RankedCandidateResult> empty_ranked = rank_candidates(
        {}, {}, 10000, false, "LUNCH", false, "", 5);
    assert(empty_ranked.empty());

    // 5. Splits: duplicate items & remainder paise
    SplitSummaryResult split = calculate_member_splits(
        {1, 2, 3},
        {
            MemberLineItem{1, 10000, 1},
            MemberLineItem{2, 5000, 2},
        });
    assert(split.subtotal_paise == 20000);
    assert(split.member_splits.size() == 3);
    assert(split.member_splits[0].equal_split_paise == 6667);
    assert(split.member_splits[1].equal_split_paise == 6667);
    assert(split.member_splits[2].equal_split_paise == 6666);
    assert(split.member_splits[0].item_based_paise == 10000);
    assert(split.member_splits[1].item_based_paise == 10000);
    assert(split.member_splits[2].item_based_paise == 0);

    std::cout << "All C++ engine unit tests passed!\n";
    return 0;
}
