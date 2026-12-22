"""Performance measurement without a window (plan 2, phase 11.1 and B.1).

    uv run bench --scenario standard --teams 4 --worms 4 --seconds 60 --render

Scenarios:
- standard:   AI versus AI with the standard scheme (frame, simulation and render times)
- gedraenge:  8 teams x 8 worms (crowded map)
- luftschlag: many simultaneous explosions (craters, later terrain collapse)
- ki:         thinking time of the AI per turn only (no rendering, no pacing)

Prints a short table and writes JSON (--out). Times are wall-clock milliseconds.
"""

import argparse
import json
import os
import platform
import random
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

SCENARIOS = ("standard", "gedraenge", "luftschlag", "ki")
FRAME_BUDGET_MS = 1000 / 60


@dataclass
class Samples:
    frame: list[float] = field(default_factory=list)
    sim: list[float] = field(default_factory=list)
    render: list[float] = field(default_factory=list)
    ai_turn: list[float] = field(default_factory=list)


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile (0 for an empty list)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(share * len(ordered)) - 1))
    return ordered[index]


def _summary(values: list[float], keys: tuple[str, ...] = ("p50", "p95", "p99")) -> dict:
    shares = {"p50": 0.50, "p95": 0.95, "p99": 0.99}
    result = {key: round(percentile(values, shares[key]), 2) for key in keys}
    if values:
        result["max"] = round(max(values), 2)
    return result


def _configs(teams: int, level: str = "schwer") -> list:
    from src.core.match import TeamConfig

    colors = [(244, 63, 94), (56, 189, 248), (250, 204, 21), (74, 222, 128)]
    return [
        TeamConfig(f"Team {i + 1}", colors[i % len(colors)], True, difficulty=level)
        for i in range(teams)
    ]


def _scheme(worms: int, scenario: str, collapse: str = "aus"):
    from src.core.scheme import load_scheme_by_name

    scheme = load_scheme_by_name("Standard").copy()
    scheme.worms.count = worms
    scheme.terrain.collapse = collapse
    scheme.turn.handover_time = 0
    if scenario == "luftschlag":
        scheme.crates.chance = 0.0
    return scheme


def _timed(update, dt: float) -> float:
    """Run one AI update and return its duration (s)."""
    start = time.perf_counter()
    update(dt)
    return time.perf_counter() - start


def run_frames(
    scenario: str,
    teams: int,
    worms: int,
    seconds: float,
    render: bool,
    seed: int,
    collapse: str = "aus",
    zoom: float | None = None,
):
    """Frame/simulation/render times of a MatchScene driven at a fixed 60 Hz."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame

    from src.core.constants import SIM_DT
    from src.core.entities import Projectile
    from src.core.match import Phase
    from src.maps import RANDOM_MAP
    from src.scenes.match_scene import MatchScene
    from src.settings import SCREEN_HEIGHT, SCREEN_WIDTH

    pygame.init()
    pygame.display.set_mode((1, 1))
    canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    scene = _zoomed(
        MatchScene(_configs(teams), RANDOM_MAP, _scheme(worms, scenario, collapse), seed), zoom
    )
    scene.sound.enabled = False
    match = scene.match
    rng = random.Random(seed)
    samples = Samples()
    frames = int(seconds / SIM_DT)
    for frame in range(frames):
        if scenario == "luftschlag" and frame % 30 == 0:
            for _ in range(5):  # five rockets rain down every half second
                x = rng.uniform(100, match.world.terrain.width - 100)
                match.world.add_projectile(
                    Projectile("bazooka", x=x, y=20, vx=0, vy=50, explosion_radius=45, damage=0)
                )
        start = time.perf_counter()
        scene.update(SIM_DT, (0, 0))
        middle = time.perf_counter()
        if render:
            scene.draw(canvas)
        end = time.perf_counter()
        samples.sim.append((middle - start) * 1000)
        samples.render.append((end - middle) * 1000)
        samples.frame.append((end - start) * 1000)
        if match.phase == Phase.GAME_OVER:
            scheme = _scheme(worms, scenario, collapse)
            scene = _zoomed(MatchScene(_configs(teams), RANDOM_MAP, scheme, seed + frame), zoom)
            scene.sound.enabled = False
            match = scene.match
    return samples  # no pygame.quit(): cached fonts stay valid for later runs


def run_ai(teams: int, worms: int, seconds: float, seed: int) -> Samples:
    """Thinking time per AI turn (seconds), measured headless without pacing."""
    from src.core.ai import AIController
    from src.core.constants import SIM_DT, WORLD_HEIGHT, WORLD_WIDTH
    from src.core.mapgen import generate_terrain
    from src.core.match import Match, Phase

    samples = Samples()
    budget = seconds
    game = 0
    while budget > 0:
        scheme = _scheme(worms, "ki")
        terrain = generate_terrain(
            WORLD_WIDTH, WORLD_HEIGHT, scheme.terrain.water_level, seed + game
        )
        match = Match.create(_configs(teams), terrain, seed + game, scheme)
        ai = AIController(match)
        ai.think_steps = 1_000_000
        per_turn: dict[int, float] = {}
        start = time.perf_counter()
        for _ in range(int(40 * (scheme.turn.turn_time + 30) / SIM_DT)):
            turn = match.turn_number
            per_turn[turn] = per_turn.get(turn, 0.0) + _timed(ai.update, SIM_DT)
            match.update(SIM_DT)
            if match.phase == Phase.GAME_OVER or turn > 40:
                break
        samples.ai_turn += list(per_turn.values())
        budget -= time.perf_counter() - start
        game += 1
    return samples


def machine_info() -> dict:
    from src.core import native

    return {
        "cpu": platform.processor() or platform.machine(),
        "cores": os.cpu_count(),
        "python": platform.python_version(),
        "os": f"{platform.system()}-{platform.release()}",
        "backend": native.backend_name(),
    }


def _zoomed(scene, zoom: float | None):  # type: ignore[no-untyped-def]
    """Fix the camera zoom of a match scene (None: the zoom from the options)."""
    if zoom is not None:
        scene.user_zoom = scene.camera.clamp_zoom(zoom)
        scene.camera.set_zoom(scene.user_zoom)
        scene.camera.zoom_to(scene.user_zoom)
    return scene


def report(
    scenario: str,
    teams: int,
    worms: int,
    render: bool,
    samples: Samples,
    collapse: str = "aus",
    zoom: float | None = None,
) -> dict:
    from src.core import native

    result: dict = {
        "scenario": scenario,
        "backend": native.backend_name(),
        "teams": teams,
        "worms": worms,
        "render": render,
        "collapse": collapse,
        "zoom": zoom,
        "frames": len(samples.frame),
    }
    if samples.frame:
        result["frame_ms"] = _summary(samples.frame)
        result["sim_ms"] = _summary(samples.sim, ("p50", "p95"))
        if render:
            result["render_ms"] = _summary(samples.render, ("p50", "p95"))
        result["budget_ok"] = percentile(samples.frame, 0.95) <= FRAME_BUDGET_MS
    if samples.ai_turn:
        result["ai_turn_s"] = {
            "p50": round(statistics.median(samples.ai_turn), 3),
            "max": round(max(samples.ai_turn), 3),
            "turns": len(samples.ai_turn),
        }
    result["machine"] = machine_info()
    return result


def table(result: dict) -> str:
    lines = [
        f"Szenario {result['scenario']} · {result['teams']} × {result['worms']} Würmer · "
        f"Physik {result['backend']}"
        + (" · mit Grafik" if result.get("render") else "")
        + (f" · Erdrutsch {result['collapse']}" if result.get("collapse", "aus") != "aus" else "")
        + (f" · Zoom {result['zoom']:g}×" if result.get("zoom") else "")
    ]
    for key, label in (("frame_ms", "Bild"), ("sim_ms", "Simulation"), ("render_ms", "Grafik")):
        if key in result:
            values = " · ".join(f"{k} {v:.2f}" for k, v in result[key].items())
            lines.append(f"  {label:<11} ms: {values}")
    if "ai_turn_s" in result:
        ai = result["ai_turn_s"]
        lines.append(
            f"  KI-Zug     s : p50 {ai['p50']:.3f} · max {ai['max']:.3f} ({ai['turns']} Züge)"
        )
    if "budget_ok" in result:
        verdict = "erreicht" if result["budget_ok"] else "verfehlt"
        lines.append(f"  60-FPS-Ziel (p95 ≤ {FRAME_BUDGET_MS:.1f} ms): {verdict}")
    return "\n".join(lines)


def run(
    scenario: str,
    teams: int,
    worms: int,
    seconds: float,
    render: bool,
    seed: int = 1,
    collapse: str = "aus",
    zoom: float | None = None,
) -> dict:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unbekanntes Szenario: {scenario}")
    if scenario == "gedraenge":
        teams, worms = max(teams, 8), max(worms, 8)
    if scenario == "ki":
        samples = run_ai(teams, worms, seconds, seed)
        render = False
    else:
        samples = run_frames(scenario, teams, worms, seconds, render, seed, collapse, zoom)
    return report(scenario, teams, worms, render, samples, collapse, zoom)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Leistungsmessung ohne Fenster")
    parser.add_argument("--scenario", choices=SCENARIOS, default="standard")
    parser.add_argument("--teams", type=int, default=4)
    parser.add_argument("--worms", type=int, default=4)
    parser.add_argument("--seconds", type=float, default=60.0, help="simulierte Sekunden")
    parser.add_argument("--render", action="store_true", help="Grafik mitmessen")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--collapse", choices=("aus", "klein", "voll"), default="aus")
    parser.add_argument("--zoom", type=float, default=None, help="Kamera-Zoom (Standard: Optionen)")
    parser.add_argument("--out", default="", help="JSON-Datei (leer = keine)")
    args = parser.parse_args(argv)
    result = run(
        args.scenario,
        args.teams,
        args.worms,
        args.seconds,
        args.render,
        args.seed,
        args.collapse,
        args.zoom,
    )
    print(table(result))
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(f"Geschrieben: {args.out}")
    sys.exit(0)


if __name__ == "__main__":
    main()
