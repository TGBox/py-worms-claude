"""Flight trails per projectile (plan 3, 19.4): smoke, sparks, glitter, fire or none.

A weapon may name its trail in `params["trail"]` (also in mods). Without it the trail follows
from the weapon's behaviour: rockets smoke, fused explosives leave none, the dynamite fuse
sparks, crazy weapons glitter and burning weapons leave fire. Only the renderer reads this.
"""

from src.core.weapons import Category, get_weapon
from src.core.weapons.params import TRAIL_CHOICES as TRAIL_KINDS

# Weapons whose default would be wrong.
_OVERRIDES = {
    "dynamite": "spark",
    "molotov": "fire",
    "napalm": "fire",
    "fridges": "none",
    "bow": "none",
    "stickymine": "none",
    "meteor": "fire",  # sudden death meteors are not a weapon
}


def trail_of(key: str) -> str:
    """The trail of a projectile with this `weapon_key` (children of clusters trail nothing)."""
    if key.endswith(":child"):
        return "none"
    if key in _OVERRIDES:
        explicit = _weapon_param(key)
        return explicit or _OVERRIDES[key]
    try:
        weapon = get_weapon(key)
    except KeyError:
        return "none"
    explicit = weapon.param("trail")
    if explicit in TRAIL_KINDS:
        return explicit
    if weapon.category == Category.CRAZY:
        return "glitter"
    if weapon.param("fuse") is not None or weapon.param("bounce") is not None:
        return "none"
    if weapon.behavior in ("ballistic", "homing", "cluster", "airstrike"):
        return "smoke"
    return "none"


def _weapon_param(key: str) -> str:
    try:
        value = get_weapon(key).param("trail")
    except KeyError:
        return ""
    return value if value in TRAIL_KINDS else ""
