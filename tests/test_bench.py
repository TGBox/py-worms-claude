"""Phase 11.1: the headless benchmark runs every scenario and reports its numbers."""

import json

import pytest

from src import bench


def test_percentile_uses_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]
    assert bench.percentile(values, 0.5) == 50
    assert bench.percentile(values, 0.95) == 95
    assert bench.percentile([], 0.95) == 0


@pytest.mark.parametrize("scenario", ["standard", "luftschlag"])
def test_frame_scenarios_report_frame_sim_and_render_times(scenario: str) -> None:
    result = bench.run(scenario, teams=2, worms=2, seconds=2, render=True)
    assert result["frames"] == 120
    for key in ("frame_ms", "sim_ms", "render_ms"):
        assert result[key]["p50"] >= 0
    assert isinstance(result["budget_ok"], bool)
    assert "Szenario" in bench.table(result)
    json.dumps(result)  # serialisable for --out


def test_ai_scenario_reports_thinking_time_per_turn() -> None:
    result = bench.run("ki", teams=2, worms=2, seconds=1, render=False)
    assert result["ai_turn_s"]["turns"] >= 1
    assert "frame_ms" not in result
