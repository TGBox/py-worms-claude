"""Balance lab (plan 2, phase 12.7 and B.3): every weapon measured on purpose.

    uv run tournament --lab --games-per-weapon 20 --out docs/balance/labor-1.2

The standard tournament only sees weapons the standard scheme hands out. In the lab every team
gets a pool of three weapons with unlimited ammo and no delay: the weapon under test plus bazooka
and grenade for comparison. The AI must use the tested weapon whenever it finds a plan for it
(`AIController(force=key)`). Tools are measured by the gain of the shot after them.
"""

import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from src.core import native
from src.core.ai import AIController
from src.core.constants import SIM_DT, WORLD_HEIGHT, WORLD_WIDTH
from src.core.mapgen import generate_terrain
from src.core.match import Match, Phase, TeamConfig
from src.core.scheme import GameScheme
from src.core.stats import WeaponStats
from src.core.weapons import AIKind, all_weapons, get_weapon

LAB_LEVEL = "experte"  # knows every weapon and tool
LAB_TURNS = 16  # turns per lab game (enough to use the weapon, no need to finish)
COMPARISON = ("bazooka", "grenade")
PARTNERS = {"lasersight": ("shotgun",)}  # tools that only help a certain kind of weapon
MIN_LAB_USES = 30  # plan B.3
MIN_COVERAGE = 0.40
DAMAGE_BAND = (0.6, 1.5)
LIMITED_BAND = (0.6, 3.0)
TEAM_COLORS = [(244, 63, 94), (56, 189, 248)]


@dataclass
class LabGame:
    weapon: str
    seed: int
    turns: int
    uses: int  # uses of the tested weapon
    stats: dict[str, WeaponStats] = field(default_factory=dict)
    gains: list[float] = field(default_factory=list)  # tools: shot score after minus before


@dataclass
class LabRow:
    weapon: str
    name: str
    tool: bool
    games: int
    turns: int
    uses: int
    stats: WeaponStats
    gains: list[float]

    @property
    def coverage(self) -> float:
        return self.uses / self.turns if self.turns else 0.0

    @property
    def mean_gain(self) -> float:
        return float(statistics.mean(self.gains)) if self.gains else 0.0


def lab_weapons() -> list[str]:
    """Every weapon the AI can use (shots, tools and modifiers)."""
    return [w.key for w in all_weapons() if w.ai is not None]


def is_tool(key: str) -> bool:
    weapon = get_weapon(key)
    return weapon.ai is not None and weapon.ai.kind in (AIKind.REPOSITION, AIKind.MODIFIER)


def lab_scheme(key: str, worms: int = 3) -> GameScheme:
    scheme = GameScheme()
    scheme.worms.count = worms
    scheme.crates.chance = 0.0
    scheme.rules.super_weapons = "normal"
    pool = {key, *COMPARISON, *PARTNERS.get(key, ())}
    for weapon in all_weapons():
        options = scheme.weapon(weapon.key)
        options.delay = 0
        options.ammo = -1 if weapon.key in pool else 0
    return scheme


def play_lab_game(key: str, seed: int, worms: int = 3, turns: int = LAB_TURNS) -> LabGame:
    scheme = lab_scheme(key, worms)
    configs = [
        TeamConfig(f"Team {i + 1}", TEAM_COLORS[i], True, difficulty=LAB_LEVEL) for i in range(2)
    ]
    terrain = generate_terrain(WORLD_WIDTH, WORLD_HEIGHT, scheme.terrain.water_level, seed)
    match = Match.create(configs, terrain, seed, scheme)
    ai = AIController(match, force=key)
    ai.think_steps = 1_000_000
    limit = int(turns * (scheme.turn.turn_time + 30) / SIM_DT)
    for _ in range(limit):
        ai.update(SIM_DT)
        match.update(SIM_DT)
        if match.phase == Phase.GAME_OVER or match.turn_number > turns:
            break
    stats = dict(match.stats.weapons)
    uses = stats[key].uses if key in stats else 0
    gains = [gain for tool, gain in ai.tool_log if tool == key]
    return LabGame(key, seed, min(match.turn_number, turns), uses, stats, gains)


def _play(job: tuple[str, int, int]) -> LabGame:
    if job[0].startswith("mod."):  # spawned workers (Windows) start without the mods
        try:
            get_weapon(job[0])
        except KeyError:
            from src.core import mods

            mods.activate_saved()
    return play_lab_game(*job)


def run_lab(
    weapons: list[str],
    games_per_weapon: int,
    seed: int = 1,
    worms: int = 3,
    workers: int = 1,
    progress: bool = False,
) -> list[LabRow]:
    games: list[LabGame] = []
    start = time.perf_counter()
    jobs = [(key, seed + i, worms) for key in weapons for i in range(games_per_weapon)]
    games += _run(jobs, workers, progress, start)
    # Rarely usable weapons get up to twice as many extra games to reach MIN_LAB_USES.
    extra = []
    for key in weapons:
        uses = sum(g.uses for g in games if g.weapon == key)
        if uses < MIN_LAB_USES and not is_tool(key):
            first = seed + games_per_weapon
            extra += [(key, first + i, worms) for i in range(2 * games_per_weapon)]
    games += _run(extra, workers, progress, start)
    return summarize(weapons, games)


def _run(
    jobs: list[tuple[str, int, int]], workers: int, progress: bool, start: float
) -> list[LabGame]:
    games: list[LabGame] = []
    if workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(workers) as pool:
            for game in pool.map(_play, jobs, chunksize=1):
                games.append(game)
                _progress(progress, len(games), len(jobs), start)
    else:
        for job in jobs:
            games.append(_play(job))
            _progress(progress, len(games), len(jobs), start)
    return games


def _progress(enabled: bool, done: int, total: int, start: float) -> None:
    if enabled:
        import sys

        elapsed = time.perf_counter() - start
        print(f"\r{done}/{total} Laborpartien · {elapsed:.0f} s", end="", file=sys.stderr)
        if done == total:
            print(file=sys.stderr)


def summarize(weapons: list[str], games: list[LabGame]) -> list[LabRow]:
    rows = []
    for key in weapons:
        own = [g for g in games if g.weapon == key]
        stats = WeaponStats()
        for game in own:
            part = game.stats.get(key)
            if part is None:
                continue
            stats.uses += part.uses
            stats.enemy_damage += part.enemy_damage
            stats.self_damage += part.self_damage
            stats.team_damage += part.team_damage
            stats.kills += part.kills
            stats.drowned += part.drowned
        rows.append(
            LabRow(
                key,
                get_weapon(key).name,
                is_tool(key),
                len(own),
                sum(g.turns for g in own),
                sum(g.uses for g in own),
                stats,
                [gain for g in own for gain in g.gains],
            )
        )
    return rows


def situational(key: str) -> bool:
    """Weapons that only fit special situations (close range, walkable path, odd effects)."""
    weapon = get_weapon(key)
    kinds = (AIKind.MELEE, AIKind.PLACED, AIKind.SPECIAL, AIKind.WALKER)
    return weapon.ai is not None and weapon.ai.kind in kinds


def judge_lab(rows: list[LabRow]) -> dict[str, object]:
    """Corridors of plan B.3: enough uses, enough coverage, damage band, tools gain.

    Coverage is judged for ordinary shots only: tools are meant for being stuck, situational
    weapons for close range or special spots (see the decision log of phase 12).
    """
    shots = [r for r in rows if not r.tool and r.stats.uses]
    damage = [r.stats.damage_per_use for r in shots if r.stats.damage_per_use > 0]
    median = float(statistics.median(damage)) if damage else 0.0
    few_uses = [r.weapon for r in rows if r.uses < MIN_LAB_USES and not r.tool]
    low_coverage = [
        r.weapon
        for r in rows
        if not r.tool and not situational(r.weapon) and r.coverage < MIN_COVERAGE
    ]
    outliers = {}
    for row in shots:
        weapon = get_weapon(row.weapon)
        special = weapon.ai is not None and weapon.ai.kind == AIKind.SPECIAL
        exempt = special or weapon.param("fun") or (weapon.ai and weapon.ai.reserve)
        if row.stats.damage_per_use == 0 or exempt:
            continue  # specials, joke weapons (params "fun") and reserve weapons are not judged
        low, high = LIMITED_BAND if 0 < weapon.default_ammo <= 2 else DAMAGE_BAND
        factor = row.stats.damage_per_use / median if median else 0.0
        if not low <= factor <= high:
            outliers[row.weapon] = factor
    no_gain = [r.weapon for r in rows if r.tool and r.gains and r.mean_gain <= 0]
    return {
        "median": median,
        "few_uses": few_uses,
        "low_coverage": low_coverage,
        "outliers": outliers,
        "no_gain": no_gain,
    }


def write_lab_markdown(path: Path, rows: list[LabRow], games: int, seconds: float) -> None:
    verdict = judge_lab(rows)
    median = verdict["median"]
    assert isinstance(median, float)
    few, low = verdict["few_uses"], verdict["low_coverage"]
    outliers, no_gain = verdict["outliers"], verdict["no_gain"]
    assert isinstance(few, list) and isinstance(low, list)
    assert isinstance(outliers, dict) and isinstance(no_gain, list)
    lines = [
        "# Waffenlabor",
        "",
        (
            f"{len(rows)} Waffen × {games} Partien · Stufe {LAB_LEVEL} · 2 Teams × 3 Würmer · "
            f"{LAB_TURNS} Züge je Partie · Physik {native.backend_name()} · {seconds:.0f} s"
        ),
        "",
        "Pool je Partie: geprüfte Waffe + Bazooka + Granate, Munition unbegrenzt, keine Kisten.",
        "Die KI muss die geprüfte Waffe nehmen, sobald sie dafür einen Plan findet.",
        "Selten nutzbare Waffen bekommen bis zu doppelt so viele Zusatzpartien.",
        "Abdeckung wird nur für normale Waffen bewertet (nicht für Werkzeuge, Nahkampf,",
        "gelegte und Spezialwaffen), Werkzeuge über den Gewinn des Schusses danach.",
        "Spaßwaffen (Gummiente, Konfetti), Spezial- und Reservewaffen fehlen im Schadenskorridor.",
        "",
        "## Korridore (Plan 2, B.3)",
        "",
        "| Prüfung | Wert | Korridor | |",
        "| --- | --- | --- | --- |",
        _row("Waffen mit < 30 Einsätzen (ohne Werkzeuge)", len(few), "0", not few),
        _row("Normale Waffen mit < 40 % Abdeckung", len(low), "0", not low),
        _row(
            "Waffen außerhalb 0,6–1,5 × Median (begrenzte 0,6–3,0)",
            len(outliers),
            "0",
            not outliers,
        ),
        _row("Werkzeuge ohne Positionsgewinn", len(no_gain), "0", not no_gain),
        "",
        "## Waffen",
        "",
        "| Waffe | Einsätze | Abdeckung | Schaden/Einsatz | × Median | Eigen-Anteil | Kills | Gewinn |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in sorted(rows, key=lambda r: (r.tool, -r.uses)):
        s = row.stats
        factor = f"{s.damage_per_use / median:.2f}" if median and not row.tool else "–"
        gain = f"{row.mean_gain:+.1f}" if row.gains else "–"
        marks = []
        if row.weapon in few or row.weapon in low:
            marks.append("selten")
        if row.weapon in outliers:
            marks.append("Schaden")
        if row.weapon in no_gain:
            marks.append("kein Gewinn")
        mark = f" ⚠ {', '.join(marks)}" if marks else ""
        lines.append(
            f"| {row.name}{mark} | {row.uses} | {row.coverage:.0%} | {s.damage_per_use:.1f} | "
            f"{factor} | {s.self_damage_share:.0%} | {s.kills} | {gain} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _row(label: str, value: int, band: str, passed: bool) -> str:
    return f"| {label} | {value} | {band} | {'✅' if passed else '❌'} |"
