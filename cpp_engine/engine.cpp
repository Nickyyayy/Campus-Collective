// Swiggy Campus Collective — C++17 Computation Engine Implementation

#include "engine.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <unordered_map>
#include <unordered_set>

namespace campus_collective {

namespace {

std::string to_upper(const std::string& input) {
    std::string out = input;
    for (size_t i = 0; i < out.size(); ++i) {
        out[i] = static_cast<char>(std::toupper(static_cast<unsigned char>(out[i])));
    }
    return out;
}

std::string to_lower(const std::string& input) {
    std::string out = input;
    for (size_t i = 0; i < out.size(); ++i) {
        out[i] = static_cast<char>(std::tolower(static_cast<unsigned char>(out[i])));
    }
    return out;
}

double clamp_unit(double value) {
    if (value < 0.0) return 0.0;
    if (value > 1.0) return 1.0;
    return value;
}

double round_score(double value) {
    return std::round(clamp_unit(value) * 1000.0) / 1000.0;
}

bool contains_tag(const std::unordered_set<std::string>& tags, const std::string& target) {
    return tags.find(target) != tags.end();
}

double compute_meal_occasion_score(
    const MenuCandidateInput& candidate,
    const std::string& meal_occasion,
    const std::string& season_context) {
    std::string meal = to_upper(meal_occasion);
    std::string cat = to_upper(candidate.category);
    std::string name = to_upper(candidate.name);
    double score = 0.55;

    if (meal == "BREAKFAST") {
        if (cat == "BREAKFAST" || cat == "DOSA") {
            score = 0.95;
        } else if (cat == "WRAPS" || cat == "ROLLS" || cat == "SALADS") {
            score = 0.72;
        } else if (cat == "BIRYANI" || cat == "PIZZA") {
            score = 0.30;
        }
    } else if (meal == "LUNCH") {
        if (cat == "BOWLS" || cat == "COMBOS" || cat == "BIRYANI" || cat == "MAINS") {
            score = 0.95;
        } else if (cat == "DOSA" || cat == "NOODLES" || cat == "WRAPS" || cat == "ROLLS") {
            score = 0.78;
        } else if (cat == "SIDES") {
            score = 0.45;
        }
    } else if (meal == "SNACKS") {
        if (cat == "STARTERS" || cat == "SIDES" || cat == "ROLLS" || cat == "WRAPS" || cat == "DOSA") {
            score = 0.94;
        } else if (cat == "SALADS" || cat == "BURGERS") {
            score = 0.75;
        } else if (cat == "BIRYANI") {
            score = 0.42;
        }
    } else if (meal == "DINNER") {
        if (cat == "BOWLS" || cat == "MAINS" || cat == "BIRYANI" || cat == "NOODLES" || cat == "PIZZA" || cat == "BURGERS") {
            score = 0.94;
        } else if (cat == "COMBOS" || cat == "ROLLS" || cat == "WRAPS") {
            score = 0.78;
        }
    } else if (meal == "LATE_NIGHT") {
        if (cat == "WRAPS" || cat == "ROLLS" || cat == "NOODLES" || cat == "BURGERS" || cat == "PIZZA" || cat == "SIDES") {
            score = 0.95;
        } else if (cat == "STARTERS" || cat == "BOWLS") {
            score = 0.72;
        }
    }

    std::string season = to_upper(season_context);
    if (!season.empty()) {
        if (season == "MONSOON" || season == "WINTER") {
            if (cat == "NOODLES" || cat == "BIRYANI" || cat == "BOWLS" || cat == "DOSA" ||
                name.find("HOT") != std::string::npos || name.find("MASALA") != std::string::npos) {
                score += 0.06;
            }
        } else if (season == "SUMMER") {
            if (cat == "SALADS" || cat == "WRAPS" || name.find("CURD") != std::string::npos) {
                score += 0.06;
            }
        }
    }

    return clamp_unit(score);
}

}  // namespace

BudgetFeasibilityResult check_budget_feasibility(
    long long budget_paise,
    long long already_spent_paise,
    const std::vector<long long>& candidate_prices_paise,
    int active_member_count,
    long long max_member_limit_paise) {
    long long candidate_total = 0;
    for (size_t i = 0; i < candidate_prices_paise.size(); ++i) {
        if (candidate_prices_paise[i] > 0) {
            candidate_total += candidate_prices_paise[i];
        }
    }

    long long safe_spent = already_spent_paise > 0 ? already_spent_paise : 0;
    long long projected = safe_spent + candidate_total;
    int member_divisor = active_member_count > 0 ? active_member_count : 1;
    long long per_member = candidate_total / member_divisor;

    bool member_ok = true;
    if (max_member_limit_paise >= 0) {
        member_ok = per_member <= max_member_limit_paise;
    }

    if (budget_paise < 0) {
        return BudgetFeasibilityResult{
            true,
            member_ok,
            candidate_total,
            projected,
            0,
            per_member,
            0.0,
        };
    }

    long long remaining = budget_paise - projected;
    bool feasible = (projected <= budget_paise) && member_ok;
    double util = 0.0;
    if (budget_paise > 0) {
        util = static_cast<double>(projected) / static_cast<double>(budget_paise);
    } else if (projected > 0) {
        util = 1.0;
    }

    return BudgetFeasibilityResult{
        feasible,
        member_ok,
        candidate_total,
        projected,
        remaining,
        per_member,
        std::round(util * 1000.0) / 1000.0,
    };
}

PreferenceMatchResult score_preference_compatibility(
    const MenuCandidateInput& candidate,
    const std::vector<MemberPreferenceInput>& members) {
    if (!candidate.is_available) {
        return PreferenceMatchResult{false, 0.0, 0.0, 0.0, 0.0, "Item is currently unavailable"};
    }

    std::unordered_set<std::string> item_tags;
    for (size_t i = 0; i < candidate.dietary_tags.size(); ++i) {
        item_tags.insert(to_upper(candidate.dietary_tags[i]));
    }
    std::string item_name_upper = to_upper(candidate.name);
    std::string item_name_lower = to_lower(candidate.name);
    std::string item_cat_lower = to_lower(candidate.category);
    std::string item_cuisine_lower = to_lower(candidate.cuisine);

    if (members.empty()) {
        return PreferenceMatchResult{true, 0.5, 0.5, 0.5, 0.0, ""};
    }

    int cuisine_matches = 0;
    int dietary_alignments = 0;
    int dislike_hits = 0;

    for (size_t m_idx = 0; m_idx < members.size(); ++m_idx) {
        const MemberPreferenceInput& m = members[m_idx];

        // 1. Hard allergy exclusions
        for (size_t a_idx = 0; a_idx < m.allergy_tags.size(); ++a_idx) {
            std::string allergy = to_upper(m.allergy_tags[a_idx]);
            if (allergy.empty()) continue;

            std::string contains_key = "CONTAINS_" + allergy;
            if (contains_tag(item_tags, contains_key) || contains_tag(item_tags, allergy)) {
                return PreferenceMatchResult{
                    false,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    "Excluded by member allergy: " + allergy,
                };
            }
            if (allergy == "PEANUTS" &&
                (contains_tag(item_tags, "CONTAINS_PEANUT") ||
                 item_name_upper.find("PEANUT") != std::string::npos)) {
                return PreferenceMatchResult{
                    false, 0.0, 0.0, 0.0, 0.0, "Excluded by member allergy: PEANUTS"
                };
            }
        }

        // 2. Hard dietary exclusions across active group members
        bool member_is_vegan = false;
        bool member_is_veg = false;
        bool member_needs_gf = false;
        for (size_t d_idx = 0; d_idx < m.dietary_tags.size(); ++d_idx) {
            std::string dtag = to_upper(m.dietary_tags[d_idx]);
            if (dtag == "VEGAN") member_is_vegan = true;
            if (dtag == "VEG") member_is_veg = true;
            if (dtag == "GLUTEN_FREE") member_needs_gf = true;
        }

        if (member_is_vegan) {
            if (contains_tag(item_tags, "NON_VEG") ||
                contains_tag(item_tags, "CONTAINS_DAIRY") ||
                contains_tag(item_tags, "CONTAINS_EGG")) {
                return PreferenceMatchResult{
                    false, 0.0, 0.0, 0.0, 0.0, "Excluded by active VEGAN restriction"
                };
            }
        }
        if (member_is_veg && contains_tag(item_tags, "NON_VEG")) {
            return PreferenceMatchResult{
                false, 0.0, 0.0, 0.0, 0.0, "Excluded by active VEG restriction"
            };
        }
        if (member_needs_gf && !contains_tag(item_tags, "GLUTEN_FREE")) {
            return PreferenceMatchResult{
                false, 0.0, 0.0, 0.0, 0.0, "Excluded by active GLUTEN_FREE restriction"
            };
        }

        // 3. Cuisine preference match
        bool matched_cuisine = false;
        for (size_t c_idx = 0; c_idx < m.cuisine_preferences.size(); ++c_idx) {
            if (to_lower(m.cuisine_preferences[c_idx]) == item_cuisine_lower) {
                matched_cuisine = true;
                break;
            }
        }
        if (matched_cuisine) {
            ++cuisine_matches;
        }

        // 4. Positive dietary alignment
        if (member_is_vegan && contains_tag(item_tags, "VEGAN")) {
            ++dietary_alignments;
        } else if (member_is_veg && contains_tag(item_tags, "VEG")) {
            ++dietary_alignments;
        } else if (!member_is_veg && !member_is_vegan) {
            ++dietary_alignments;  // Flexible member aligns with safe items
        }

        // 5. Soft dislikes check
        for (size_t dis_idx = 0; dis_idx < m.dislikes.size(); ++dis_idx) {
            std::string dis = to_lower(m.dislikes[dis_idx]);
            if (dis.empty()) continue;
            if (item_name_lower.find(dis) != std::string::npos ||
                item_cat_lower.find(dis) != std::string::npos) {
                ++dislike_hits;
                break;
            }
        }
    }

    double member_count = static_cast<double>(members.size());
    double cuisine_score = static_cast<double>(cuisine_matches) / member_count;
    double dietary_score = static_cast<double>(dietary_alignments) / member_count;
    double dislike_penalty = clamp_unit((static_cast<double>(dislike_hits) / member_count) * 0.45);

    double compat = clamp_unit(0.55 * cuisine_score + 0.45 * dietary_score - dislike_penalty);
    return PreferenceMatchResult{
        true,
        round_score(compat),
        round_score(cuisine_score),
        round_score(dietary_score),
        round_score(dislike_penalty),
        "",
    };
}

std::vector<RankedCandidateResult> rank_candidates(
    const std::vector<MenuCandidateInput>& candidates,
    const std::vector<MemberPreferenceInput>& members,
    long long remaining_budget_paise,
    bool has_budget,
    const std::string& meal_occasion,
    bool memory_used,
    const std::string& season_context,
    int max_results) {
    std::vector<RankedCandidateResult> ranked;
    if (candidates.empty() || max_results <= 0) {
        return ranked;
    }

    long long min_member_limit = -1;
    for (size_t i = 0; i < members.size(); ++i) {
        long long lim = members[i].budget_limit_paise;
        if (lim >= 0 && (min_member_limit < 0 || lim < min_member_limit)) {
            min_member_limit = lim;
        }
    }
    int member_count = members.empty() ? 1 : static_cast<int>(members.size());

    for (size_t i = 0; i < candidates.size(); ++i) {
        const MenuCandidateInput& c = candidates[i];
        PreferenceMatchResult pref = score_preference_compatibility(c, members);
        if (!pref.is_safe) {
            continue;
        }

        // Enforce group budget & optional member limits
        if (has_budget) {
            if (remaining_budget_paise <= 0 && c.price_paise > 0) {
                continue;
            }
            if (c.price_paise > remaining_budget_paise) {
                continue;
            }
        }

        BudgetFeasibilityResult bf = check_budget_feasibility(
            has_budget ? remaining_budget_paise : -1,
            0,
            std::vector<long long>{c.price_paise},
            member_count,
            min_member_limit);
        if (!bf.feasible) {
            continue;
        }

        double budget_score = 0.75;
        if (has_budget) {
            if (remaining_budget_paise == 0) {
                budget_score = c.price_paise == 0 ? 1.0 : 0.0;
            } else {
                double ratio = static_cast<double>(c.price_paise) /
                               static_cast<double>(remaining_budget_paise);
                if (ratio <= 0.55) {
                    budget_score = 0.96;
                } else if (ratio <= 0.80) {
                    budget_score = 0.82;
                } else {
                    budget_score = 0.62;
                }
            }
        } else {
            double excess = c.price_paise > 10000 ? static_cast<double>(c.price_paise - 10000) : 0.0;
            budget_score = clamp_unit(0.95 - std::min(0.45, excess / 30000.0));
        }

        double meal_score = compute_meal_occasion_score(c, meal_occasion, season_context);

        double memory_score = 0.0;
        double rep_penalty = 0.0;
        if (memory_used) {
            double cuisine_boost = std::min(0.55, c.memory_cuisine_share * 1.1);
            double rest_boost = c.memory_restaurant_count > 0 ? 0.25 : 0.0;
            double novelty_bonus =
                (c.memory_restaurant_count >= 1 && c.memory_item_count == 0) ? 0.15 : 0.0;
            memory_score = clamp_unit(0.35 + cuisine_boost + rest_boost + novelty_bonus);

            if (c.ordered_most_recently) {
                rep_penalty += 0.30;
            }
            if (c.memory_item_count >= 2) {
                rep_penalty += std::min(0.25, 0.08 * static_cast<double>(c.memory_item_count));
            } else if (c.memory_item_count == 1) {
                rep_penalty += 0.10;
            }
            rep_penalty = clamp_unit(rep_penalty);
        }

        double composite = 0.0;
        if (memory_used) {
            double mem_net = clamp_unit(memory_score - rep_penalty);
            composite = 0.38 * pref.compatibility_score +
                        0.24 * budget_score +
                        0.18 * meal_score +
                        0.20 * mem_net;
        } else {
            composite = 0.48 * pref.compatibility_score +
                        0.30 * budget_score +
                        0.22 * meal_score;
        }

        std::vector<std::string> reasons;
        if (pref.cuisine_match_score >= 0.5) {
            reasons.push_back("CUISINE_MATCH");
        }
        if (pref.dietary_alignment_score >= 0.99) {
            reasons.push_back("ALL_MEMBERS_DIET_SAFE");
        }
        if (budget_score >= 0.80) {
            reasons.push_back("BUDGET_FRIENDLY");
        }
        if (meal_score >= 0.80) {
            reasons.push_back("MEAL_TIMING_FIT");
        }
        if (memory_used && c.memory_cuisine_share > 0.0 && rep_penalty < 0.20) {
            reasons.push_back("GROUP_FAVORITE_CUISINE");
        }
        if (memory_used && c.memory_item_count == 0 && c.memory_cuisine_share > 0.0) {
            reasons.push_back("FRESH_VARIETY");
        }
        if (rep_penalty >= 0.20) {
            reasons.push_back("REPETITION_PENALIZED");
        }

        RankedCandidateResult res;
        res.menu_item_id = c.menu_item_id;
        res.group_score = round_score(composite);
        res.preference_score = round_score(pref.compatibility_score);
        res.budget_score = round_score(budget_score);
        res.meal_score = round_score(meal_score);
        res.memory_score = round_score(memory_score);
        res.repetition_penalty = round_score(rep_penalty);
        res.budget_suitable = bf.feasible;
        res.reason_tags = reasons;
        ranked.push_back(res);
    }

    std::sort(
        ranked.begin(),
        ranked.end(),
        [&candidates](const RankedCandidateResult& a, const RankedCandidateResult& b) {
            if (std::abs(a.group_score - b.group_score) > 1e-6) {
                return a.group_score > b.group_score;
            }
            return a.menu_item_id < b.menu_item_id;
        });

    if (static_cast<int>(ranked.size()) > max_results) {
        ranked.resize(static_cast<size_t>(max_results));
    }
    return ranked;
}

SplitSummaryResult calculate_member_splits(
    const std::vector<long long>& active_member_ids,
    const std::vector<MemberLineItem>& line_items) {
    std::vector<long long> ordered_ids;
    std::unordered_map<long long, long long> item_totals;

    for (size_t i = 0; i < active_member_ids.size(); ++i) {
        long long uid = active_member_ids[i];
        if (item_totals.find(uid) == item_totals.end()) {
            ordered_ids.push_back(uid);
            item_totals[uid] = 0;
        }
    }

    long long subtotal = 0;
    for (size_t i = 0; i < line_items.size(); ++i) {
        const MemberLineItem& li = line_items[i];
        if (li.quantity <= 0 || li.unit_price_paise < 0) {
            continue;
        }
        long long line_total = li.unit_price_paise * static_cast<long long>(li.quantity);
        subtotal += line_total;

        if (item_totals.find(li.payer_member_id) == item_totals.end()) {
            ordered_ids.push_back(li.payer_member_id);
            item_totals[li.payer_member_id] = 0;
        }
        item_totals[li.payer_member_id] += line_total;
    }

    std::unordered_map<long long, long long> equal_totals;
    if (!active_member_ids.empty() && subtotal > 0) {
        long long count = static_cast<long long>(active_member_ids.size());
        long long base_share = subtotal / count;
        long long remainder = subtotal % count;
        for (size_t i = 0; i < active_member_ids.size(); ++i) {
            long long extra = (static_cast<long long>(i) < remainder) ? 1 : 0;
            equal_totals[active_member_ids[i]] = base_share + extra;
        }
    }

    std::vector<MemberSplitResult> splits;
    splits.reserve(ordered_ids.size());
    for (size_t i = 0; i < ordered_ids.size(); ++i) {
        long long uid = ordered_ids[i];
        MemberSplitResult ms;
        ms.user_id = uid;
        ms.item_based_paise = item_totals[uid];
        ms.equal_split_paise = equal_totals.find(uid) != equal_totals.end() ? equal_totals[uid] : 0;
        splits.push_back(ms);
    }

    return SplitSummaryResult{subtotal, splits};
}

}  // namespace campus_collective
