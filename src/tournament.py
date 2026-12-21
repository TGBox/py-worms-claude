"""Balance lab: headless AI-versus-AI tournaments with per-weapon statistics (plan 3b.2, B.7).

    uv run tournament --games 200 --seed 1 --scheme Standard --teams 2 --worms 3 --out turnier
    uv run tournament --lab --games-per-weapon 20 --out labor   (balance lab, plan 2 B.3)

Writes <out>.csv (one row per weapon) and <out>.md (summary with the balance corridors of 3b.3).
"""

import argparse
import csv
import statistics
import sys
import time
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from src.core import native
from src.core.ai import AIController
from src.core.constants import SIM_DT, WORLD_HEIGHT, WORLD_WIDTH
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, TeamConfig
from src.core.scheme import GameScheme, load_scheme_by_name
from src.core.stats import WeaponStats
from src.core.weapons import AIKind, all_weapons, get_weapon

TEAM_COLORS = [(244, 63, 94), (56, 189, 248), (250, 204, 21), (74, 222, 128)]
MAX_TURNS = 60
# Balance corridors (plan 3b.3)
DAMAGE_BAND = (0.6, 1.5)  # x median damage per use (reserve weapons excluded)
LIMITED_BAND = (0.6, 3.0)  # weapons with 1-2 shots per match may hit harder
MAX_SELF_SHARE = 0.15
TURN_BAND = (12, 30)
FAIRNESS_BAND = (0.40, 0.60)
MIN_USES = 15  # fewer uses are reported but not judged


@dataclass
class GameResult:
    seed: int
    winner: int | None  # team index, None = draw/timeout
    turns: int
    weapons: dict[str, WeaponStats] = field(default_factory=dict)


BALANCE_LEVEL = "schwer"  # balance is measured between strong players (plan 10.6)


@dataclass
class Settings:
    scheme_name: str = "Standard"
    teams: int = 2
    worms: int = 3
    difficulties: tuple[str, ...] = ()  # per team; empty = "schwer" for all (balance level)
    personalities: tuple[str, ...] = ()
    max_turns: int = MAX_TURNS


def play_game(seed: int, settings: Settings) -> GameResult:
    scheme = load_scheme_by_name(settings.scheme_name) if settings.scheme_name else GameScheme()
    scheme.worms.count = settings.worms
    configs = [
        TeamConfig(
            f"Team {i + 1}",
            TEAM_COLORS[i % len(TEAM_COLORS)],
            True,
            difficulty=settings.difficulties[i]
            if i < len(settings.difficulties)
            else BALANCE_LEVEL,
            personality=(
                settings.personalities[i] if i < len(settings.personalities) else "ausgewogen"
            ),
        )
        for i in range(settings.teams)
    ]
    terrain = generate_terrain(WORLD_WIDTH, WORLD_HEIGHT, scheme.terrain.water_level, seed)
    match = Match.create(configs, terrain, seed, scheme)
    ai = AIController(match)
    ai.think_steps = 1_000_000  # think instantly: no wall-clock pacing needed headless
    max_turns = settings.max_turns
    limit = int(max_turns * (scheme.turn.turn_time + 30) / SIM_DT)
    for _ in range(limit):
        ai.update(SIM_DT)
        match.update(SIM_DT)
        if match.phase == Phase.GAME_OVER or match.turn_number > max_turns:
            break
    winner = match.teams.index(match.winner) if match.winner is not None else None
    if match.phase != Phase.GAME_OVER:
        winner = None
    return GameResult(seed, winner, match.turn_number, dict(match.stats.weapons))


def _play(args: tuple[int, Settings]) -> GameResult:
    return play_game(*args)


def run_tournament(
    games: int, seed: int, settings: Settings, workers: int = 1, progress: bool = False
) -> list[GameResult]:
    jobs = [(seed + i, settings) for i in range(games)]
    results: list[GameResult] = []
    start = time.perf_counter()
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            for result in pool.map(_play, jobs, chunksize=1):
                results.append(result)
                _report(progress, len(results), games, start)
    else:
        for job in jobs:
            results.append(_play(job))
            _report(progress, len(results), games, start)
    return results


def _report(enabled: bool, done: int, total: int, start: float) -> None:
    if enabled:
        elapsed = time.perf_counter() - start
        print(f"\r{done}/{total} Partien · {elapsed:.0f} s", end="", file=sys.stderr, flush=True)
        if done == total:
            print(file=sys.stderr)


# --------------------------------------------------------------------------- analysis
def merge(results: Iterable[GameResult]) -> dict[str, WeaponStats]:
    total: dict[str, WeaponStats] = {}
    for result in results:
        for key, stats in result.weapons.items():
            into = total.setdefault(key, WeaponStats())
            into.uses += stats.uses
            into.enemy_damage += stats.enemy_damage
            into.self_damage += stats.self_damage
            into.team_damage += stats.team_damage
            into.kills += stats.kills
            into.drowned += stats.drowned
    return total


def _is_weapon(key: str) -> bool:
    """A real weapon (not a map object, tool or turn modifier: they deal no damage)."""
    try:
        weapon = get_weapon(key)
    except KeyError:
        return False
    tools = (AIKind.REPOSITION, AIKind.MODIFIER)
    return weapon.ai is None or weapon.ai.kind not in tools


def judge(results: list[GameResult]) -> dict[str, object]:
    """Corridor checks of plan 3b.3; returns findings for the report and tests."""
    weapons = merge(results)
    judged = {
        k: s for k, s in weapons.items() if _is_weapon(k) and s.uses >= MIN_USES and not _reserve(k)
    }
    damage = [s.damage_per_use for s in judged.values()]
    median = float(statistics.median(damage)) if damage else 0.0
    outliers = {}
    for k, s in judged.items():
        low, high = LIMITED_BAND if _limited(k) else DAMAGE_BAND
        if median and not low <= s.damage_per_use / median <= high:
            outliers[k] = s.damage_per_use / median
    finished = [r for r in results if r.winner is not None]
    mean_turns = float(statistics.mean(r.turns for r in finished)) if finished else 0.0
    first_wins = sum(1 for r in finished if r.winner == 0) / len(finished) if finished else 0.0
    enemy = sum(s.enemy_damage for k, s in weapons.items() if _is_weapon(k))
    own = sum(s.self_damage + s.team_damage for k, s in weapons.items() if _is_weapon(k))
    self_share = own / (enemy + own) if enemy + own else 0.0
    first_wins = float(first_wins)
    return {
        "median": median,
        "outliers": outliers,
        "mean_turns": mean_turns,
        "first_team_wins": first_wins,
        "self_share": self_share,
        "draws": len(results) - len(finished),
    }


def _limited(key: str) -> bool:
    return 0 < get_weapon(key).default_ammo <= 2


def _reserve(key: str) -> bool:
    weapon = get_weapon(key)
    return bool(weapon.ai and weapon.ai.reserve)


def write_csv(path: Path, results: list[GameResult]) -> None:
    weapons = merge(results)
    names = {w.key: w.name for w in all_weapons()}
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(
            [
                "waffe",
                "name",
                "einsaetze",
                "schaden_pro_einsatz",
                "gegnerschaden",
                "eigenschaden",
                "teamschaden",
                "eigen_quote",
                "kills",
                "ertrunken",
            ]
        )
        for key, s in sorted(weapons.items(), key=lambda item: -item[1].uses):
            writer.writerow(
                [
                    key,
                    names.get(key, key),
                    s.uses,
                    f"{s.damage_per_use:.1f}",
                    s.enemy_damage,
                    s.self_damage,
                    s.team_damage,
                    f"{s.self_damage_share:.2f}",
                    s.kills,
                    s.drowned,
                ]
            )


def write_markdown(
    path: Path, results: list[GameResult], settings: Settings, seconds: float
) -> None:
    verdict = judge(results)
    weapons = merge(results)
    names = {w.key: w.name for w in all_weapons()}
    turns = verdict["mean_turns"]
    first = verdict["first_team_wins"]
    self_share = verdict["self_share"]
    assert isinstance(turns, float) and isinstance(first, float) and isinstance(self_share, float)
    outliers = verdict["outliers"]
    assert isinstance(outliers, dict)
    lines = [
        "# Turnier-Auswertung",
        "",
        (
            f"{len(results)} Partien · Schema {settings.scheme_name} · {settings.teams} Teams × "
            f"{settings.worms} Würmer · Physik {native.backend_name()} · {seconds:.0f} s"
        ),
        "",
        "## Korridore (Plan 3b.3)",
        "",
        "| Prüfung | Wert | Korridor | |",
        "| --- | --- | --- | --- |",
        _row(
            "Züge pro Partie (Mittel)",
            f"{turns:.1f}",
            f"{TURN_BAND[0]}–{TURN_BAND[1]}",
            TURN_BAND[0] <= turns <= TURN_BAND[1],
        ),
        _row(
            "Siegquote Team 1",
            f"{first:.0%}",
            f"{FAIRNESS_BAND[0]:.0%}–{FAIRNESS_BAND[1]:.0%}",
            FAIRNESS_BAND[0] <= first <= FAIRNESS_BAND[1],
        ),
        _row(
            "Eigen-/Teamschaden-Anteil",
            f"{self_share:.0%}",
            f"< {MAX_SELF_SHARE:.0%}",
            self_share < MAX_SELF_SHARE,
        ),
        _row(
            "Waffen außerhalb 0,6–1,5 × Median (begrenzte: 0,6–3,0)",
            str(len(outliers)),
            "0",
            not outliers,
        ),
        f"| Unentschieden (Zuglimit {MAX_TURNS}) | {verdict['draws']} | | |",
        "",
        "## Waffen",
        "",
        "| Waffe | Einsätze | Schaden/Einsatz | × Median | Eigen-Anteil | Kills | Ertrunken |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    median = verdict["median"]
    assert isinstance(median, float | int)
    for key, s in sorted(weapons.items(), key=lambda item: -item[1].uses):
        factor = f"{s.damage_per_use / median:.2f}" if median and _is_weapon(key) else "–"
        mark = " ⚠" if key in outliers else ""
        lines.append(
            f"| {names.get(key, key)}{mark} | {s.uses} | {s.damage_per_use:.1f} | {factor} | "
            f"{s.self_damage_share:.0%} | {s.kills} | {s.drowned} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _row(label: str, value: str, band: str, passed: bool) -> str:
    return f"| {label} | {value} | {band} | {'✅' if passed else '❌'} |"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="KI-Turnier für die Waffenbalance")
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--scheme", default="Standard")
    parser.add_argument("--teams", type=int, default=2)
    parser.add_argument("--worms", type=int, default=3)
    parser.add_argument("--workers", type=int, default=0, help="0 = alle Kerne")
    parser.add_argument("--out", default="turnier")
    parser.add_argument("--difficulty", nargs="*", default=[], help="KI-Stufe pro Team")
    parser.add_argument("--personality", nargs="*", default=[], help="Persönlichkeit pro Team")
    parser.add_argument("--lab", action="store_true", help="Waffenlabor: jede Waffe gezielt")
    parser.add_argument("--games-per-weapon", type=int, default=20)
    parser.add_argument("--weapons", default="", help="Labor: Komma-Liste (leer = alle)")
    args = parser.parse_args(argv)
    import os

    workers = args.workers or max(1, os.cpu_count() or 1)
    from src.core import mods

    active = mods.activate_saved()  # mod weapons (workshop) can be measured too (14.7)
    if active:
        print("Aktive Mods: " + ", ".join(m.label for m in active))
    if args.lab:
        from src import lab

        keys = [k for k in args.weapons.split(",") if k] or lab.lab_weapons()
        start = time.perf_counter()
        rows = lab.run_lab(keys, args.games_per_weapon, args.seed, args.worms, workers, True)
        seconds = time.perf_counter() - start
        # Append the suffix: names like "labor-1.2" must not lose their version number.
        out = Path(args.out if args.out.endswith(".md") else f"{args.out}.md")
        lab.write_lab_markdown(out, rows, args.games_per_weapon, seconds)
        print(f"Fertig in {seconds:.0f} s: {out}")
        return
    settings = Settings(
        args.scheme, args.teams, args.worms, tuple(args.difficulty), tuple(args.personality)
    )
    start = time.perf_counter()
    results = run_tournament(args.games, args.seed, settings, workers, progress=True)
    seconds = time.perf_counter() - start
    base = args.out.removesuffix(".md")  # "turnier-1.2" keeps its version number
    csv_path, md_path = Path(f"{base}.csv"), Path(f"{base}.md")
    write_csv(csv_path, results)
    write_markdown(md_path, results, settings, seconds)
    print(f"Fertig in {seconds:.0f} s: {csv_path}, {md_path}")


if __name__ == "__main__":
    main()
