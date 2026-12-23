"""Allowed weapon parameters per behavior (plan 2, phase 14.1 and B.5.2).

Mods may only combine existing behaviors with checked parameters. The allowed keys, types and
ranges are derived from the built-in catalog, so they always cover every built-in weapon and
grow with it: a number may range from 0 (or the smallest built-in value, if negative) up to
RANGE_FACTOR times the largest built-in value; texts must be one of the built-in values.
Nested dicts (the actor spec) are checked the same way per actor kind.
"""

import functools
from dataclasses import dataclass, field
from typing import Any

RANGE_FACTOR = 3.0
COMMON = {  # keys every behavior accepts (AI estimates and markers)
    "ai_radius": (float, 0.0, 200.0),
    "ai_damage": (float, 0.0, 200.0),
    "fun": (bool, 0.0, 1.0),
}
TRAIL_CHOICES = ("fire", "glitter", "none", "smoke", "spark")  # flight trail, only drawn
IGNORED = {"ai_skip", "super"}  # not for mods: super weapons stay built-in


@dataclass(frozen=True)
class ParamSpec:
    kind: type  # int, float, bool, str or dict
    low: float = 0.0
    high: float = 0.0
    choices: tuple[str, ...] = ()
    nested: dict[str, "ParamSpec"] = field(default_factory=dict, hash=False)

    def describe(self) -> str:
        """Short German description for docs/mods.md."""
        if self.kind is bool:
            return "ja/nein"
        if self.kind is str:
            return "eins von: " + ", ".join(f"`{c}`" for c in self.choices)
        if self.kind is dict:
            return "Objekt (siehe unten)"
        number = "Ganzzahl" if self.kind is int else "Zahl"
        return f"{number} {_fmt(self.low)} bis {_fmt(self.high)}"


def _fmt(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _merge(values: list[Any]) -> ParamSpec:
    """Spec that covers all built-in values of one key."""
    if all(isinstance(v, bool) for v in values):
        return ParamSpec(bool, 0, 1)
    if all(isinstance(v, str) for v in values):
        return ParamSpec(str, choices=tuple(sorted(set(values))))
    if all(isinstance(v, dict) for v in values):
        return ParamSpec(dict, nested=_specs_from([v for v in values]))
    numbers = [float(v) for v in values if isinstance(v, int | float) and not isinstance(v, bool)]
    if len(numbers) != len(values):
        return ParamSpec(str, choices=())  # mixed types: not allowed for mods
    kind = int if all(isinstance(v, int) for v in values) else float
    low = min(0.0, min(numbers))
    high = max(numbers) * RANGE_FACTOR if max(numbers) > 0 else 0.0
    return ParamSpec(kind, low, high)


def _specs_from(dicts: list[dict[str, Any]]) -> dict[str, ParamSpec]:
    collected: dict[str, list[Any]] = {}
    for params in dicts:
        for key, value in params.items():
            if key not in IGNORED:
                collected.setdefault(key, []).append(value)
    return {key: _merge(values) for key, values in sorted(collected.items())}


@functools.cache
def param_specs(behavior: str) -> dict[str, ParamSpec]:
    """Allowed parameters of a behavior (built-in weapons only, mods do not widen them)."""
    from src.core.weapons.catalog import CATALOG  # includes the crazy catalog

    builtins = [w for w in CATALOG if w.behavior == behavior]
    specs = _specs_from([dict(w.params) for w in builtins])
    for key, (kind, low, high) in COMMON.items():
        specs.setdefault(key, ParamSpec(kind, low, high))
    specs.setdefault("trail", ParamSpec(str, choices=TRAIL_CHOICES))  # plan 3, 19.4
    return specs


def behaviors_for_mods() -> list[str]:
    """Behaviors a mod may use: those of the built-in weapons."""
    from src.core.weapons.catalog import CATALOG

    return sorted({w.behavior for w in CATALOG})


def check_params(behavior: str, params: dict[str, Any]) -> list[str]:
    """German error messages for parameters outside the allowed keys, types or ranges."""
    return _check(param_specs(behavior), params, "")


def _check(specs: dict[str, ParamSpec], params: Any, prefix: str) -> list[str]:
    if not isinstance(params, dict):
        return [f"„{prefix or 'params'}“ muss ein Objekt sein"]
    errors = []
    for key, value in params.items():
        name = f"{prefix}{key}"
        spec = specs.get(key)
        if spec is None:
            errors.append(f"unbekannter Parameter „{name}“")
            continue
        errors += _check_value(spec, value, name)
    return errors


def _check_value(spec: ParamSpec, value: Any, name: str) -> list[str]:
    if spec.kind is dict:
        return _check(spec.nested, value, f"{name}.")
    if spec.kind is bool:
        return [] if isinstance(value, bool) else [f"„{name}“ muss ja/nein sein"]
    if spec.kind is str:
        if isinstance(value, str) and value in spec.choices:
            return []
        allowed = ", ".join(spec.choices) or "keine"
        return [f"„{name}“ muss einer dieser Werte sein: {allowed}"]
    if isinstance(value, bool) or not isinstance(value, int | float):
        return [f"„{name}“ muss eine Zahl sein"]
    if spec.kind is int and not float(value).is_integer():
        return [f"„{name}“ muss eine Ganzzahl sein"]
    if not spec.low <= value <= spec.high:
        return [f"„{name}“ liegt außerhalb von {_fmt(spec.low)} bis {_fmt(spec.high)}"]
    return []
