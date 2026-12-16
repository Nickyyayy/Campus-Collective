"""Stage 2 Optional LLM Explanation Adapter with strict candidate-ID validation and fallback.

Rules enforced:
- LLM is strictly optional; AI_PROVIDER=none or missing API key uses deterministic explanations.
- LLM only explains already-ranked candidate IDs; it can never introduce new items or restaurants.
- Invalid candidate IDs, malformed responses, timeouts, or provider errors trigger safe fallback.
"""

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx


@dataclass(frozen=True)
class ExplanationCandidate:
    menu_item_id: int
    name: str
    restaurant_name: str
    price_paise: int
    group_score: float
    cuisine: str = ""
    reason_tags: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class GroupExplanationContext:
    group_type: str = "TEMPORARY"
    member_count: int = 1
    meal_occasion: str = "LUNCH"
    memory_used: bool = False
    has_budget: bool = False
    remaining_budget_paise: Optional[int] = None


def _format_inr(paise: int) -> str:
    rupees = paise / 100
    return f"₹{rupees:.0f}" if paise % 100 == 0 else f"₹{rupees:.2f}"


def _build_deterministic_reason(
    c: ExplanationCandidate,
    ctx: Optional[GroupExplanationContext],
) -> str:
    highlights: list[str] = []
    tags = set(c.reason_tags)

    if "ALL_MEMBERS_DIET_SAFE" in tags:
        highlights.append("passes all active members' dietary & allergy rules")
    else:
        highlights.append("meets active members' safety restrictions")

    if "CUISINE_MATCH" in tags:
        highlights.append("matches group cuisine preferences")
    if "GROUP_FAVORITE_CUISINE" in tags:
        highlights.append("aligns with your group's past favorite cuisine")
    if "FRESH_VARIETY" in tags:
        highlights.append("adds fresh variety from a trusted spot")
    if "MEAL_TIMING_FIT" in tags and ctx is not None:
        highlights.append(f"suits {ctx.meal_occasion.lower().replace('_', ' ')} timing")
    if "BUDGET_FRIENDLY" in tags:
        highlights.append(f"fits comfortably within budget at {_format_inr(c.price_paise)}")
    if "REPETITION_PENALIZED" in tags:
        highlights.append("ordered recently (ranked lower for variety)")

    if not highlights:
        return f"{c.name} from {c.restaurant_name} fits the group's active restrictions and budget."

    summary = ", ".join(highlights[:3])
    return f"{c.name} ({c.restaurant_name}, {_format_inr(c.price_paise)}): {summary}."


def explain_candidates_fallback(
    candidates: list[ExplanationCandidate],
    group_context: Optional[GroupExplanationContext] = None,
) -> dict[int, str]:
    """Deterministic explanation generator (safe without an LLM)."""
    return {c.menu_item_id: _build_deterministic_reason(c, group_context) for c in candidates}


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _parse_and_validate_llm_json(
    raw_text: str,
    valid_ids: set[int],
) -> dict[int, str]:
    """Extract explanations strictly matching valid_ids; reject invented or invalid IDs."""
    cleaned = _strip_code_fences(raw_text)
    parsed = json.loads(cleaned)

    validated: dict[int, str] = {}
    items: Any = None
    if isinstance(parsed, dict):
        if "explanations" in parsed and isinstance(parsed["explanations"], list):
            items = parsed["explanations"]
        else:
            # Also handle {"12": "..."} dictionary shape safely
            for k, v in parsed.items():
                try:
                    cid = int(k)
                except (TypeError, ValueError):
                    continue
                if cid in valid_ids and isinstance(v, str) and v.strip():
                    validated[cid] = v.strip()[:260]
            return validated
    elif isinstance(parsed, list):
        items = parsed

    if not isinstance(items, list):
        return {}

    for entry in items:
        if not isinstance(entry, dict):
            continue
        raw_id = entry.get("menu_item_id")
        raw_exp = entry.get("explanation")
        if raw_id is None or not isinstance(raw_exp, str):
            continue
        try:
            cid = int(raw_id)
        except (TypeError, ValueError):
            continue
        if cid not in valid_ids:
            # Reject any candidate ID that was not in the ranked input
            continue
        text = raw_exp.strip()
        if text:
            validated[cid] = text[:260]
    return validated


def _build_llm_prompt(
    candidates: list[ExplanationCandidate],
    ctx: GroupExplanationContext,
) -> str:
    candidate_payload = [
        {
            "menu_item_id": c.menu_item_id,
            "name": c.name,
            "restaurant_name": c.restaurant_name,
            "cuisine": c.cuisine,
            "price_inr": _format_inr(c.price_paise),
            "group_score": c.group_score,
            "signals": list(c.reason_tags),
        }
        for c in candidates
    ]
    context_payload = {
        "group_type": ctx.group_type,
        "active_member_count": ctx.member_count,
        "meal_occasion": ctx.meal_occasion,
        "memory_used": ctx.memory_used,
        "has_budget": ctx.has_budget,
        "remaining_budget_inr": (
            _format_inr(ctx.remaining_budget_paise)
            if ctx.remaining_budget_paise is not None
            else None
        ),
    }
    return (
        "You are explaining pre-ranked group food recommendations for Swiggy Campus Collective.\n"
        "STRICT RULES:\n"
        "1. Explain ONLY the provided menu_item_id candidates. Never invent dishes, restaurants, or prices.\n"
        "2. Keep explanations group-centric (never single out an individual).\n"
        "3. Return valid JSON ONLY with shape: "
        '{"explanations": [{"menu_item_id": <int>, "explanation": "<1 concise sentence>"}]}\n\n'
        f"GROUP CONTEXT:\n{json.dumps(context_payload)}\n\n"
        f"RANKED CANDIDATES:\n{json.dumps(candidate_payload)}\n"
    )


def _call_openai(prompt: str, api_key: str) -> str:
    model = os.getenv("AI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    resp = httpx.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=8.0,
    )
    resp.raise_for_status()
    data = resp.json()
    return str(data["choices"][0]["message"]["content"])


def _call_gemini(prompt: str, api_key: str) -> str:
    model = os.getenv("AI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    resp = httpx.post(
        url,
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        },
        timeout=8.0,
    )
    resp.raise_for_status()
    data = resp.json()
    return str(data["candidates"][0]["content"]["parts"][0]["text"])


def generate_candidate_explanations(
    candidates: list[ExplanationCandidate],
    group_context: Optional[GroupExplanationContext] = None,
) -> tuple[dict[int, str], bool, str]:
    """Generate concise explanations via optional LLM, with deterministic fallback.

    Returns (explanations_by_menu_item_id, used_llm, provider_label).
    """
    if not candidates:
        return {}, False, "none"

    ctx = group_context or GroupExplanationContext()
    fallback = explain_candidates_fallback(candidates, ctx)

    provider = (os.getenv("AI_PROVIDER") or "none").strip().lower()
    api_key = (os.getenv("AI_API_KEY") or "").strip()
    if provider in ("", "none", "off", "disabled") or not api_key:
        return fallback, False, "none"

    prompt = _build_llm_prompt(candidates, ctx)
    valid_ids = {c.menu_item_id for c in candidates}

    try:
        if provider == "openai":
            raw = _call_openai(prompt, api_key)
        elif provider == "gemini":
            raw = _call_gemini(prompt, api_key)
        else:
            return fallback, False, "none"

        validated = _parse_and_validate_llm_json(raw, valid_ids)
        if not validated:
            return fallback, False, f"{provider}_fallback"

        merged = dict(fallback)
        merged.update(validated)
        return merged, True, provider
    except Exception:
        return fallback, False, f"{provider}_fallback"
