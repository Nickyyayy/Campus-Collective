// pybind11 bindings for Swiggy Campus Collective C++17 computation engine

#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include "engine.h"

namespace py = pybind11;
using namespace campus_collective;

PYBIND11_MODULE(campus_engine, m) {
    m.doc() = "Swiggy Campus Collective C++17 computation engine (integer paise + group ranking)";

    py::class_<BudgetFeasibilityResult>(m, "BudgetFeasibilityResult")
        .def_readonly("feasible", &BudgetFeasibilityResult::feasible)
        .def_readonly("member_limit_feasible", &BudgetFeasibilityResult::member_limit_feasible)
        .def_readonly("candidate_total_paise", &BudgetFeasibilityResult::candidate_total_paise)
        .def_readonly("projected_total_paise", &BudgetFeasibilityResult::projected_total_paise)
        .def_readonly("remaining_paise", &BudgetFeasibilityResult::remaining_paise)
        .def_readonly("per_member_paise", &BudgetFeasibilityResult::per_member_paise)
        .def_readonly("utilization_ratio", &BudgetFeasibilityResult::utilization_ratio);

    py::class_<MemberPreferenceInput>(m, "MemberPreferenceInput")
        .def(py::init<>())
        .def_readwrite("user_id", &MemberPreferenceInput::user_id)
        .def_readwrite("cuisine_preferences", &MemberPreferenceInput::cuisine_preferences)
        .def_readwrite("dietary_tags", &MemberPreferenceInput::dietary_tags)
        .def_readwrite("allergy_tags", &MemberPreferenceInput::allergy_tags)
        .def_readwrite("dislikes", &MemberPreferenceInput::dislikes)
        .def_readwrite("budget_limit_paise", &MemberPreferenceInput::budget_limit_paise);

    py::class_<MenuCandidateInput>(m, "MenuCandidateInput")
        .def(py::init<>())
        .def_readwrite("menu_item_id", &MenuCandidateInput::menu_item_id)
        .def_readwrite("restaurant_id", &MenuCandidateInput::restaurant_id)
        .def_readwrite("name", &MenuCandidateInput::name)
        .def_readwrite("restaurant_name", &MenuCandidateInput::restaurant_name)
        .def_readwrite("cuisine", &MenuCandidateInput::cuisine)
        .def_readwrite("category", &MenuCandidateInput::category)
        .def_readwrite("price_paise", &MenuCandidateInput::price_paise)
        .def_readwrite("dietary_tags", &MenuCandidateInput::dietary_tags)
        .def_readwrite("is_available", &MenuCandidateInput::is_available)
        .def_readwrite("memory_item_count", &MenuCandidateInput::memory_item_count)
        .def_readwrite("memory_restaurant_count", &MenuCandidateInput::memory_restaurant_count)
        .def_readwrite("memory_cuisine_share", &MenuCandidateInput::memory_cuisine_share)
        .def_readwrite("ordered_most_recently", &MenuCandidateInput::ordered_most_recently);

    py::class_<PreferenceMatchResult>(m, "PreferenceMatchResult")
        .def_readonly("is_safe", &PreferenceMatchResult::is_safe)
        .def_readonly("compatibility_score", &PreferenceMatchResult::compatibility_score)
        .def_readonly("cuisine_match_score", &PreferenceMatchResult::cuisine_match_score)
        .def_readonly("dietary_alignment_score", &PreferenceMatchResult::dietary_alignment_score)
        .def_readonly("dislike_penalty", &PreferenceMatchResult::dislike_penalty)
        .def_readonly("exclusion_reason", &PreferenceMatchResult::exclusion_reason);

    py::class_<RankedCandidateResult>(m, "RankedCandidateResult")
        .def_readonly("menu_item_id", &RankedCandidateResult::menu_item_id)
        .def_readonly("group_score", &RankedCandidateResult::group_score)
        .def_readonly("preference_score", &RankedCandidateResult::preference_score)
        .def_readonly("budget_score", &RankedCandidateResult::budget_score)
        .def_readonly("meal_score", &RankedCandidateResult::meal_score)
        .def_readonly("memory_score", &RankedCandidateResult::memory_score)
        .def_readonly("repetition_penalty", &RankedCandidateResult::repetition_penalty)
        .def_readonly("budget_suitable", &RankedCandidateResult::budget_suitable)
        .def_readonly("reason_tags", &RankedCandidateResult::reason_tags);

    py::class_<MemberLineItem>(m, "MemberLineItem")
        .def(py::init<>())
        .def_readwrite("payer_member_id", &MemberLineItem::payer_member_id)
        .def_readwrite("unit_price_paise", &MemberLineItem::unit_price_paise)
        .def_readwrite("quantity", &MemberLineItem::quantity);

    py::class_<MemberSplitResult>(m, "MemberSplitResult")
        .def_readonly("user_id", &MemberSplitResult::user_id)
        .def_readonly("item_based_paise", &MemberSplitResult::item_based_paise)
        .def_readonly("equal_split_paise", &MemberSplitResult::equal_split_paise);

    py::class_<SplitSummaryResult>(m, "SplitSummaryResult")
        .def_readonly("subtotal_paise", &SplitSummaryResult::subtotal_paise)
        .def_readonly("member_splits", &SplitSummaryResult::member_splits);

    m.def(
        "check_budget_feasibility",
        &check_budget_feasibility,
        py::arg("budget_paise"),
        py::arg("already_spent_paise"),
        py::arg("candidate_prices_paise"),
        py::arg("active_member_count") = 1,
        py::arg("max_member_limit_paise") = -1);

    m.def(
        "score_preference_compatibility",
        &score_preference_compatibility,
        py::arg("candidate"),
        py::arg("members"));

    m.def(
        "rank_candidates",
        &rank_candidates,
        py::arg("candidates"),
        py::arg("members"),
        py::arg("remaining_budget_paise"),
        py::arg("has_budget"),
        py::arg("meal_occasion"),
        py::arg("memory_used"),
        py::arg("season_context") = "",
        py::arg("max_results") = 6);

    m.def(
        "calculate_member_splits",
        &calculate_member_splits,
        py::arg("active_member_ids"),
        py::arg("line_items"));
}
