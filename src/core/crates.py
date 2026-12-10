"""Crate contents: weighted draws from the scheme (see Phase 3 of the implementation plan)."""

import random

from src.core.entities import CrateContent
from src.core.scheme import GameScheme
from src.core.weapons import Category, all_weapons


def weighted_choice(rng: random.Random, weights: dict[str, float]) -> str | None:
    """One key, chosen with probability proportional to its weight (None if all are 0)."""
    total = sum(w for w in weights.values() if w > 0)
    if total <= 0:
        return None
    roll = rng.random() * total
    for key, weight in weights.items():
        if weight <= 0:
            continue
        roll -= weight
        if roll < 0:
            return key
    return next(key for key, weight in reversed(weights.items()) if weight > 0)


def kind_weights(scheme: GameScheme) -> dict[str, float]:
    crates = scheme.crates
    return {
        "waffe": crates.weight_weapon,
        "gesundheit": crates.weight_health,
        "werkzeug": crates.weight_tool,
    }


def item_weights(scheme: GameScheme, tools: bool) -> dict[str, float]:
    """Crate weight per weapon (tools or not), from the scheme's weapon options."""
    return {
        w.key: scheme.weapon(w.key).crate_weight
        for w in all_weapons()
        if (w.category == Category.TOOL) == tools
        and not (w.param("super") and scheme.rules.super_weapons == "aus")
    }


def draw_content(rng: random.Random, scheme: GameScheme) -> CrateContent:
    """Roll what a new crate holds. A trap roll overrides the kind."""
    crates = scheme.crates
    if rng.random() < crates.trap_chance:
        return CrateContent("falle")
    kind = weighted_choice(rng, kind_weights(scheme)) or "gesundheit"
    if kind == "gesundheit":
        return CrateContent("gesundheit", amount=crates.health_amount)
    key = weighted_choice(rng, item_weights(scheme, tools=kind == "werkzeug"))
    if key is None:
        return CrateContent("gesundheit", amount=crates.health_amount)
    return CrateContent(kind, weapon_key=key)
