"""Stage 2 LLM Explanation Adapter (placeholder interface for Stage 1).

In Stage 2, this module will accept already-ranked candidate menu items and group
context, call an optional configured AI provider for short explanations, and fall
back deterministically if AI_PROVIDER=none or the provider fails.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ExplanationCandidate:
    menu_item_id: int
    name: str
    restaurant_name: str
    price_paise: int
    group_score: float


def explain_candidates_fallback(candidates: list[ExplanationCandidate]) -> dict[int, str]:
    """Deterministic Stage 2 fallback explanation generator (safe without an LLM)."""
    return {
        c.menu_item_id: (
            f"{c.name} from {c.restaurant_name} fits the group's active restrictions and budget."
        )
        for c in candidates
    }
