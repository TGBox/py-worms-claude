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


# ------------------------------------------------------- records and turn files (14.4)
def test_record_with_mod_weapon_needs_the_mod() -> None:
    from src.core.constants import SIM_DT
    from src.core.mapgen import generate_terrain
    from src.core.match import Match, TeamConfig
    from src.core.record import MatchRecord

    mods.activate(["beispiel-feuerwerk"])
    configs = [TeamConfig("A", (1, 1, 1), False), TeamConfig("B", (2, 2, 2), False)]
    match = Match.create(configs, generate_terrain(2000, 1000, 930, 3), 3)
    match.select_weapon_key("mod.beispiel-feuerwerk.boeller")
    for _ in range(30):
        match.update(SIM_DT)
    record = MatchRecord.from_dict(MatchRecord.from_match(match, "Zufällig").to_dict())
    assert record.setup.mods_hash == mods.fingerprint() and record.setup.mods[0]["id"]
    record.replay(generate_terrain(2000, 1000, 930, 3))  # same mods: replays
    mods.deactivate()
    with pytest.raises(mods.ModError, match="Feuerwerk"):
        record.replay(generate_terrain(2000, 1000, 930, 3))


def test_old_records_and_turn_files_migrate_to_no_mods() -> None:
    from src.core.record import MatchRecord
    from src.core.remote import RemoteError, RemoteGame

    old = {
        "version": 1,
        "kind": "record",
        "setup": {"seed": 1, "map": "Zufällig", "scheme": {}, "teams": []},
        "commands": [],
    }
    assert MatchRecord.from_dict(old).setup.mods_hash == ""
    turns = {
        "version": 1,
        "kind": "turn",
        "game_id": "x",
        "setup": {"seed": 1, "map": "Zufällig", "scheme": {}, "teams": []},
        "turns": [],
    }
    game = RemoteGame.from_dict(turns)
    assert game.mods_hash == "" and game.mods == []
    game.mods_hash, game.mods = "abc", [{"id": "weg", "name": "Weg", "version": "1"}]
    from src.core.mapgen import generate_terrain

    with pytest.raises(RemoteError, match="braucht die Mods"):
        game.create_match(generate_terrain(2000, 1000, 930, 1))


# ------------------------------------------------------------- workshop and lab (14.5/14.7)
def test_mods_scene_toggles_and_saves(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame

    from src.scenes import mods_scene

    pygame.init()
    scene = mods_scene.ModsScene()
    example = next(m for m in scene.available if m.id == "beispiel-feuerwerk")
    scene.toggle(example)
    assert mods.load_active_ids() == ["beispiel-feuerwerk"]
    assert get_weapon("mod.beispiel-feuerwerk.wunderkerze")
    assert any("An" in item.label() for item in scene.items())
    canvas = pygame.Surface((1280, 720))
    scene.draw(canvas)
    monkeypatch.setattr(mods_scene, "open_folder", lambda path: False)
    scene._open()
    assert "Ordner" in scene.message
    scene.toggle(example)
    assert mods.load_active_ids() == [] and mods.fingerprint() == ""


def test_lab_measures_a_mod_weapon() -> None:
    from src import lab

    mods.activate(["beispiel-feuerwerk"])
    key = "mod.beispiel-feuerwerk.boeller"
    assert key in lab.lab_weapons()
    game = lab.play_lab_game(key, seed=2, worms=2, turns=4)
    assert game.uses >= 1


def test_mod_guide_is_up_to_date() -> None:
    from src import mod_docs

    assert mod_docs.DOC_PATH.read_text(encoding="utf-8") == mod_docs.render(), (
        "docs/mods.md ist veraltet: uv run mod-docs"
    )


def test_match_names_missing_mod_weapons_of_the_scheme() -> None:
    import os

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    from src.core.match import TeamConfig
    from src.core.scheme import GameScheme, WeaponOptions
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene

    scheme = GameScheme()
    scheme.worms.count = 1
    scheme.weapons["mod.weg.drache"] = WeaponOptions()
    configs = [TeamConfig("A", (1, 1, 1), True), TeamConfig("B", (2, 2, 2), True)]
    scene = MatchScene(configs, RANDOM_MAP, scheme, seed=1)
    assert scene.summary is not None and "drache" in scene.summary[0][0]


def test_mod_weapons_may_bring_a_description(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Plan 3, 17.3: the weapon menu shows one sentence per weapon, mods included."""
    from pathlib import Path

    from src.core import mods

    weapon, errors = mods.parse_weapon(
        "test",
        {
            "key": "knall",
            "name": "Knall",
            "behavior": "ballistic",
            "params": {},
            "description": "Ein kurzer Knall.",
        },
        Path(tmp_path),
    )
    assert not errors and weapon is not None and weapon.text == "Ein kurzer Knall."
    _, errors = mods.parse_weapon(
        "test",
        {
            "key": "knall",
            "name": "Knall",
            "behavior": "ballistic",
            "params": {},
            "description": "x" * 500,
        },
        Path(tmp_path),
    )
    assert any("description" in error for error in errors)
