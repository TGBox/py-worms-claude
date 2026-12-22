"""Widgets for option fields of a dataclass (labels and ranges from `scheme.option`)."""

import dataclasses
from collections.abc import Callable
from typing import Any

from src.ui.widgets import Choice, Slider, Toggle, Widget


def field_widget(
    instance: Any, name: str, on_change: Callable[[], None] | None = None, hint: str = ""
) -> Widget:
    """Choice for fields with choices, Toggle for booleans, Slider for numbers with a range."""
    meta = next(dict(f.metadata) for f in dataclasses.fields(instance) if f.name == name)
    label = meta.get("label", name)

    def setter(value: Any) -> None:
        setattr(instance, name, value)
        if on_change is not None:
            on_change()

    choices = meta.get("choices")
    current = getattr(instance, name)
    if choices:
        return Choice(
            label,
            hint,
            name,
            options=list(choices.items()),
            get=lambda: getattr(instance, name),
            set=setter,
        )
    if isinstance(current, bool):
        return Toggle(label, hint, name, get=lambda: getattr(instance, name), set=setter)
    low, high = meta.get("min", 0), meta.get("max", 100)
    step = meta.get("step", 1)
    kind = type(current)
    return Slider(
        label,
        hint,
        name,
        get=lambda: getattr(instance, name),
        set=lambda value: setter(kind(value)),
        low=low,
        high=high,
        step=step,
        fmt=lambda value: f"{value:g}",
    )
