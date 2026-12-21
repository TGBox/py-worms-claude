"""Plan 2, phase 14: weapons from mod folders (data only, checked parameters)."""

from src.core.weapons import all_weapons
from src.core.weapons.params import behaviors_for_mods, check_params, param_specs


def test_every_builtin_weapon_passes_its_own_check() -> None:
    for weapon in all_weapons():
        params = {k: v for k, v in weapon.params.items() if k not in ("ai_skip", "super")}
        assert check_params(weapon.behavior, params) == [], weapon.key


def test_unknown_keys_wrong_types_and_ranges_are_reported_in_german() -> None:
    errors = check_params("ballistic", {"radius": "groß", "damage": 10_000, "laser": 1})
    assert any("radius" in e and "Zahl" in e for e in errors)
    assert any("damage" in e and "außerhalb" in e for e in errors)
    assert any("unbekannter Parameter „laser“" in e for e in errors)
    assert check_params("ballistic", {"effect": "fire"}) == []
    assert check_params("ballistic", {"effect": "teleport_everyone"})


def test_nested_actor_specs_are_checked() -> None:
    assert "actor" in param_specs("actor")
    assert check_params("actor", {"actor": {"kind": "walker", "speed": 80}}) == []
    errors = check_params("actor", {"actor": {"kind": "drache"}})
    assert errors and "actor.kind" in errors[0]


def test_mods_may_use_every_builtin_behavior() -> None:
    assert {"ballistic", "cluster", "hitscan", "actor", "melee"} <= set(behaviors_for_mods())
