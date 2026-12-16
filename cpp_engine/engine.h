// Swiggy Campus Collective — C++17 Engine (Stage 2)
// Placeholder header defining the future pybind11-exposed computation API.
// Do not implement C++ logic in Stage 1; Python owns Stage 1 calculations.

#pragma once

#include <string>
#include <vector>

namespace campus_collective {

struct BudgetFeasibilityResult {
    bool feasible;
    long long remaining_paise;
};

struct MemberLineItem {
    long long member_id;
    long long unit_price_paise;
    int quantity;
};

struct MemberTotal {
    long long member_id;
    long long total_paise;
};

// Stage 2 interfaces (to be implemented with pybind11 in Stage 2):
// BudgetFeasibilityResult check_budget_feasibility(long long budget_paise, const std::vector<long long>& item_totals_paise);
// std::vector<MemberTotal> calculate_member_splits(const std::vector<MemberLineItem>& items);

}  // namespace campus_collective
