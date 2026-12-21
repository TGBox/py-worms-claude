"""Plan 2, phase 14: weapons from mod folders (data only, checked parameters)."""

import json

import pytest

from src.core import mods, persistence
from src.core.persistence import assets_dir
from src.core.weapons import all_weapons, get_weapon
from src.core.weapons.params import behaviors_for_mods, check_params, param_specs

EXAMPLE = assets_dir() / "mods" / "beispiel-feuerwerk"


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


# ------------------------------------------------------------------ mods.py (14.2)
@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv(persistence.DATA_DIR_ENV, str(tmp_path / "data"))
    yield
    mods.deactivate()


def write_mod(folder, data) -> None:  # type: ignore[no-untyped-def]
    folder.mkdir(parents=True)
    (folder / "mod.json").write_text(json.dumps(data), encoding="utf-8")


def test_example_mod_loads_cleanly_and_registers_namespaced_weapons() -> None:
    mod = mods.load_mod(EXAMPLE, bundled=True)
    assert mod.errors == [] and len(mod.weapons) == 3
    assert all(w.key.startswith("mod.beispiel-feuerwerk.") for w in mod.weapons)
    assert all(w.icon.endswith(".png") for w in mod.weapons)
    mods.activate(["beispiel-feuerwerk"], [mod])
    assert get_weapon("mod.beispiel-feuerwerk.rakete").name == "Silvesterrakete"
    assert mods.fingerprint() and mods.summary()[0]["version"] == "1.0.0"
    mods.deactivate()
    with pytest.raises(KeyError):
        get_weapon("mod.beispiel-feuerwerk.rakete")
    assert mods.fingerprint() == ""


def test_broken_mod_reports_every_problem_without_crashing(tmp_path) -> None:  # type: ignore[no-untyped-def]
    folder = tmp_path / "kaputt"
    write_mod(
        folder,
        {
            "format": 1,
            "id": "kaputt",
            "name": "Kaputt",
            "weapons": [
                {
                    "key": "a",
                    "name": "Typfehler",
                    "behavior": "ballistic",
                    "params": {"radius": "x"},
                },
                {
                    "key": "b",
                    "name": "Zu stark",
                    "behavior": "ballistic",
                    "params": {"damage": 9999},
                },
                {"key": "c", "name": "Magie", "behavior": "zauberei"},
                {"key": "d", "name": "Gut", "behavior": "ballistic", "params": {"damage": 20}},
            ],
        },
    )
    mod = mods.load_mod(folder)
    assert len(mod.weapons) == 1 and mod.weapons[0].name == "Gut"
    text = "\n".join(mod.errors)
    assert "Typfehler" in text and "Zu stark" in text and "unbekanntes Verhalten" in text
    assert mods.load_mod(tmp_path / "fehlt").errors  # no mod.json at all
    write_mod(tmp_path / "alt", {"format": 7, "id": "alt"})
    assert "Format" in mods.load_mod(tmp_path / "alt").errors[0]


def test_mod_weapons_cannot_replace_builtin_weapons(tmp_path) -> None:  # type: ignore[no-untyped-def]
    folder = tmp_path / "dreist"
    write_mod(
        folder,
        {
            "format": 1,
            "id": "dreist",
            "weapons": [{"key": "bazooka", "name": "Fake", "behavior": "ballistic"}],
        },
    )
    mod = mods.load_mod(folder)
    mods.activate(["dreist"], [mod])
    assert get_weapon("bazooka").name == "Bazooka"
    assert get_weapon("mod.dreist.bazooka").name == "Fake"


def test_fingerprint_ignores_key_order_and_requires_the_same_mods(tmp_path) -> None:  # type: ignore[no-untyped-def]
    a = mods.parse_mod({"format": 1, "id": "x", "version": "1", "weapons": []}, tmp_path)
    b = mods.parse_mod({"weapons": [], "version": "1", "id": "x", "format": 1}, tmp_path)
    assert mods.fingerprint([a]) == mods.fingerprint([b])
    mods.activate(["x"], [a])
    mods.require(mods.fingerprint([a]), mods.summary([a]))  # same mods: fine
    with pytest.raises(mods.ModError, match="ohne Mods"):
        mods.require("", [])
    mods.deactivate()
    with pytest.raises(mods.ModError, match="braucht die Mods"):
        mods.require("abc", [{"id": "x", "name": "X", "version": "1"}])


def test_active_mods_are_remembered_and_discovered(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert "beispiel-feuerwerk" in {m.id for m in mods.discover()}
    mods.save_active_ids(["beispiel-feuerwerk"])
    assert mods.load_active_ids() == ["beispiel-feuerwerk"]
    active = mods.activate_saved()
    assert [m.id for m in active] == ["beispiel-feuerwerk"]
    assert mods.missing_weapons({"bazooka": {}, "mod.weg.waffe": {}}) == ["mod.weg.waffe"]
