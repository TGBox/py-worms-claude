"""What special projectiles do when they go off (Phase 7): the weapon's "effect" parameter.

effect      | at the impact point
----------- | ----------------------------------------------------------------
fire        | normal blast plus burning patches ("fires" of them)
swap        | no blast: the shooter swaps places with the nearest worm
stick_mine  | no blast: becomes an armed mine where it stuck
arrow       | no blast: full damage to a worm it hit, small push
confetti    | wide, harmless-ish blast with a strong push and confetti
actor       | no blast: spawns an actor (black hole, disco ball, gas cloud, magnet)
"""

from typing import TYPE_CHECKING

from src.core.actors import Actor
from src.core.entities import MapObject, ObjectKind, Projectile, WormState
from src.core.events import Confetti, Teleported

if TYPE_CHECKING:
    from src.core.world import World

_EFFECTS: dict[str, dict] | None = None  # weapon key -> params, for weapons with an effect


def _effects() -> dict[str, dict]:
    global _EFFECTS
    if _EFFECTS is None:
        from src.core.weapons import all_weapons

        _EFFECTS = {w.key: w.params for w in all_weapons() if w.param("effect")}
    return _EFFECTS


def apply_impact(world: "World", p: Projectile, source: str) -> bool:
    """Run the weapon's effect; False means: do the normal explosion."""
    params = _effects().get(source)
    if params is None:
        return False
    effect = params["effect"]
    if effect == "fire":
        world.explode(p.x, p.y, p.explosion_radius, p.damage, source=source, attacker=p.owner)
        world.spawn_fires(
            p.x, p.y - 4, params.get("fires", 4), params.get("fire_speed", 120), source, p.owner
        )
    elif effect == "swap":
        _swap(world, p, source, params.get("reach", 90))
    elif effect == "stick_mine":
        mine = MapObject(ObjectKind.MINE, x=p.x, y=p.y, asleep=True, owner=p.owner)
        mine.arm_time = params.get("arm", 1.0)
        world.add_object(mine)
    elif effect == "arrow":
        reach = params.get("reach", 24)
        for worm in world.worms:
            if worm.alive and (worm.x - p.x) ** 2 + (worm.y - p.y) ** 2 <= reach * reach:
                world.damage_worm(worm, p.damage, source, p.owner)
                worm.vx += 140.0 if p.vx > 0 else -140.0
                worm.vy = -120.0
                worm.grounded = False
                worm.set_state(WormState.FALL)
                break
    elif effect == "confetti":
        world.explode(
            p.x, p.y, p.explosion_radius, p.damage, params.get("knockback", 2.0), source, p.owner
        )
        world.bus.emit(Confetti(p.x, p.y))
    elif effect == "actor":
        spec = dict(params["actor"])
        kind = spec.pop("kind")
        fields = {k: spec.pop(k) for k in ("radius", "blast", "damage", "life") if k in spec}
        world.add_actor(
            Actor(kind, p.x, p.y - 8, owner=p.owner, weapon_key=source, data=spec, **fields)
        )
    else:
        return False
    return True


def _swap(world: "World", p: Projectile, source: str, reach: float) -> None:
    owner = p.owner
    if owner is None or not owner.alive:
        return
    others = [
        w
        for w in world.worms
        if w.alive and w is not owner and (w.x - p.x) ** 2 + (w.y - p.y) ** 2 <= reach * reach
    ]
    if not others:
        return
    other = min(others, key=lambda w: (w.x - p.x) ** 2 + (w.y - p.y) ** 2)
    ox, oy = owner.x, owner.y
    owner.x, owner.y, other.x, other.y = other.x, other.y, ox, oy
    for worm, (fx, fy) in ((owner, (ox, oy)), (other, (owner.x, owner.y))):
        worm.vx = worm.vy = 0.0
        worm.grounded = False
        worm.set_state(WormState.FALL)
        world.bus.emit(Teleported(worm, fx, fy, worm.x, worm.y))
