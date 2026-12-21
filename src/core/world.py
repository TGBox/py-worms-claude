"""World simulation: worm movement, projectiles, explosions and damage."""

import ctypes
import math
import random
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from src.core import dmath, native, tools
from src.core.actors import Actor, update_actors
from src.core.constants import (
    BARREL_BLAST,
    BARREL_FIRES,
    BARREL_HP,
    CHUNK_DAMAGE_PER_SPEED,
    CHUNK_MAX_DAMAGE,
    CHUNK_MAX_SPEED,
    CHUNK_PUSH,
    COLLAPSE_MAX_PIXELS,
    COLLAPSE_SEED_SPACING,
    COLLAPSE_SMALL,
    CRATE_BLAST,
    CRATE_PARACHUTE_SPEED,
    CRAWL_CLIMB,
    CRAWL_SPEED_FACTOR,
    FALL_DAMAGE_PER_SPEED,
    FALL_DAMAGE_SPEED,
    FIRE_DAMAGE,
    FIRE_LIFE,
    FIRE_RADIUS,
    FIRE_TICK,
    GRAVITY,
    HOMING_DELAY,
    HOMING_SPEED,
    HOMING_TURN_RATE,
    ICE_FRICTION,
    ICE_MIN_SPEED,
    JUMP_BACKFLIP,
    JUMP_FORWARD,
    JUMP_HIGH,
    LANDING_SPEED,
    MINE_ARM_TIME,
    MINE_BLAST,
    MINE_TRIGGER_RADIUS,
    OBJECT_BOUNCE,
    PARACHUTE_DRIFT,
    PARACHUTE_SPEED,
    PROJECTILE_MAX_AGE,
    SLIDE_SPEED,
    WIND_ACCELERATION,
    WORM_BOUNCE,
    WORM_MAX_CLIMB,
    WORM_RADIUS,
    WORM_WALK_SPEED,
)
from src.core.entities import (
    AIRBORNE_STATES,
    Chunk,
    Fire,
    JumpKind,
    MapObject,
    ObjectKind,
    Projectile,
    Worm,
    WormState,
)
from src.core.events import (
    ChainReaction,
    ChunkLanded,
    ChunkLoosened,
    CrateCollected,
    Damage,
    EventBus,
    Explosion,
    MineDud,
    MineTriggered,
    Splash,
    WormDied,
    WormDrowned,
)
from src.core.impacts import apply_impact
from src.core.physics import Body, PhysicsWorld
from src.core.scheme import GameScheme
from src.core.terrain import Terrain

_SEED_RINGS: dict[int, list[tuple[float, float]]] = {}


def _seed_ring(radius: int) -> list[tuple[float, float]]:
    """Offsets of the flood-fill seeds on a ring just outside a crater (cached per radius)."""
    ring = _SEED_RINGS.get(radius)
    if ring is None:
        size = radius + 2
        count = max(12, int(2 * dmath.PI * size / COLLAPSE_SEED_SPACING))
        ring = [
            (dmath.cos(2 * dmath.PI * i / count) * size, dmath.sin(2 * dmath.PI * i / count) * size)
            for i in range(count)
        ]
        _SEED_RINGS[radius] = ring
    return ring


def steer_projectile(p: Projectile, world: "World", dt: float) -> None:
    """Homing missiles: turn towards the target and cancel gravity once the delay is over.

    Runs in Python before the (native or Python) integration step, for both backends alike.
    """
    if p.homing_target is None or p.age < HOMING_DELAY:
        return
    tx, ty = p.homing_target
    desired = dmath.atan2(ty - p.y, tx - p.x)
    current = dmath.atan2(p.vy, p.vx)
    turn = (desired - current + dmath.PI) % dmath.TWO_PI - dmath.PI
    limit = HOMING_TURN_RATE * dt
    current += max(-limit, min(limit, turn))
    p.vx = dmath.cos(current) * HOMING_SPEED
    p.vy = dmath.sin(current) * HOMING_SPEED - world.gravity * dt  # gravity cancels out
    p.wind_factor = 0.0


def step_projectile(p: Projectile, world: "World", worms: list[Any], dt: float) -> str | None:
    """Advance a projectile by dt.

    `worms` are the bodies an impact-fuse projectile hits (living worms, then map objects).

    Returns "explode" or "gone" when the projectile ends, otherwise None; the projectile's
    position is then the impact point. Pure with respect to the world (no carving, no events),
    so the AI uses it for dry runs. Runs in the Rust kernel when it is loaded.
    """
    kernel = native.kernel
    if kernel is not None:
        owner = next((i for i, w in enumerate(worms) if w is p.owner), -1)
        state = native.scratch.fill("single", native.pack_projectile(p, owner))
        flat = [value for worm in worms for value in (worm.x, worm.y)]
        terrain = world.terrain
        code = kernel.wk_step_projectiles(
            terrain.address,
            terrain.width,
            terrain.height,
            state,
            0,
            1,
            world.wind,
            world.wind_acceleration,
            world.gravity,
            dt,
            world.water_level,
            native.scratch.fill("worms", flat),
            len(worms),
        )
        native.unpack_projectile(p, state)
        return native.RESULT_NAMES[code % 4] if code < 4 else None
    p.age += dt
    if p.fuse is not None:
        p.fuse -= dt
        if p.fuse <= 0:
            return "explode"
    if p.age > PROJECTILE_MAX_AGE:
        return "explode"
    terrain = world.terrain
    if p.asleep:
        if terrain.is_solid(p.x, p.y + 3):
            return None
        p.asleep = False

    p.vx += world.wind * world.wind_acceleration * p.wind_factor * dt
    p.vy += world.gravity * dt
    dx, dy = p.vx * dt, p.vy * dt
    distance = max(abs(dy), abs(dx))
    steps = int(distance / 2.0) + 1
    sx, sy = dx / steps, dy / steps
    hit_radius_sq = (WORM_RADIUS + 2) * (WORM_RADIUS + 2)
    # Worms the projectile can hit along this frame's path (cheap broad phase).
    targets = []
    if p.bounce is None:
        reach = distance + WORM_RADIUS + 4
        for worm in worms:
            if not worm.alive or (worm is p.owner and p.age < 0.3):
                continue
            if abs(worm.x - p.x) < reach and abs(worm.y - p.y) < reach:
                targets.append(worm)
    is_solid = terrain.is_solid
    x, y = p.x, p.y
    for _ in range(steps):
        nx, ny = x + sx, y + sy
        for worm in targets:
            ax, ay = worm.x - nx, worm.y - ny
            if ax * ax + ay * ay <= hit_radius_sq:
                p.x, p.y = nx, ny
                return "explode"
        if is_solid(nx, ny):
            p.x, p.y = x, y
            if p.bounce is None:
                p.x, p.y = nx, ny
                return "explode"
            normal_x, normal_y = terrain.normal_at(nx, ny, 4)
            dot = p.vx * normal_x + p.vy * normal_y
            if dot < 0:
                p.vx -= 2 * dot * normal_x
                p.vy -= 2 * dot * normal_y
            p.vx *= p.bounce
            p.vy *= p.bounce
            if math.sqrt(p.vx * p.vx + p.vy * p.vy) < 30 and normal_y < -0.5:
                p.vx = p.vy = 0.0
                p.asleep = True
            return None
        x, y = nx, ny
    p.x, p.y = x, y

    if p.y > world.water_level or p.x < -300 or p.x > terrain.width + 300:
        return "gone"
    return None


CrateHandler = Callable[[Worm, MapObject], None]


class World(PhysicsWorld):
    def __init__(
        self,
        terrain: Terrain,
        scheme: GameScheme | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.scheme = scheme or GameScheme()
        self.rng = rng or random.Random(0)  # map objects: duds, fire lifetimes
        moon = 0.5 if self.scheme.terrain.theme == "mond" else 1.0
        super().__init__(terrain, GRAVITY * self.scheme.environment.gravity * moon)
        self.base_gravity = self.gravity
        self.ice = self.scheme.terrain.theme == "eis"  # worms keep sliding on the ground
        self.walk_factor = 1.0  # turn modifier "Schnell laufen"
        self.water_level = float(self.scheme.terrain.water_level)
        self.wind_acceleration = WIND_ACCELERATION * self.scheme.environment.wind_max
        self.worms: list[Worm] = []
        self.projectiles: list[Projectile] = []
        self.bus = EventBus()
        self.wind = 0.0
        self.dry_run = False  # AI look-ahead: no damage, no events
        self.dry_damage = 0
        self.objects: list[MapObject] = []
        self.fires: list[Fire] = []
        self.actors: list[Actor] = []  # Phase 7: walkers, fliers, area effects
        self.chunks: list[Chunk] = []  # plan 2, phase 13: loose terrain falling down
        self.collapse_override: str | None = None  # party rule "Bröselboden"
        terrain.craters.clear()  # caves and platforms of the map generator are intended
        self.crate_handler: CrateHandler | None = None  # set by the match (ammo, traps)
        self._blasts: list[tuple[float, float, float, int, float, str, Worm | None]] = []
        self._blasting = False
        self._chain = 0  # map objects detonated in the current cascade

    def all_bodies(self) -> list[Body]:
        return [*self.worms, *self.projectiles, *self.objects]

    def hit_targets(self) -> list[Any]:
        """Bodies an impact-fuse projectile detonates on: living worms, then map objects."""
        return [*(w for w in self.worms if w.alive), *(o for o in self.objects if o.alive)]

    def solid_bodies(self) -> list[Body]:
        return self.worms  # type: ignore[return-value]

    @property
    def collision_mode(self) -> str:
        return self.scheme.worms.collision

    # ----------------------------------------------------------------- setup
    def spawn_positions(
        self,
        count: int,
        rng: random.Random,
        region: tuple[float, float] | None = None,
    ) -> list[tuple[float, float]]:
        """Random standing spots on solid ground above the water, spread apart.

        `region` limits x (e.g. one castle per team in the fortress style).
        """
        positions: list[tuple[float, float]] = []
        margin = 40
        low, high = region or (margin, self.terrain.width - margin)
        for attempt in range(6000):
            # Spread out first; crowded maps (8 x 8 worms) fall back to tighter spacing. The
            # earlier stages are unchanged, so existing seeds keep their spawn points.
            min_gap = 80 if attempt < 2000 else 25 if attempt < 4000 else 2 * WORM_RADIUS + 2
            x = rng.uniform(max(margin, low), min(self.terrain.width - margin, high))
            start = rng.choice([0, 0, rng.randint(0, int(self.water_level))])
            top = self.terrain.surface_y(x, start)
            if top is None or top > self.water_level - 30 or top < WORM_RADIUS + 4:
                continue
            y = top - WORM_RADIUS - 1
            if self.terrain.circle_collides(x, y, WORM_RADIUS):
                continue
            if all(abs(x - px) >= min_gap or abs(y - py) > 40 for px, py in positions):
                positions.append((x, y))
                if len(positions) == count:
                    return positions
        raise RuntimeError("Kein Platz für alle Würmer gefunden")

    def add_worm(self, worm: Worm) -> Worm:
        worm.collides_with_bodies = self.collision_mode != "aus"
        self.worms.append(worm)
        return worm

    def add_projectile(self, projectile: Projectile) -> Projectile:
        self.projectiles.append(projectile)
        return projectile

    def add_actor(self, actor: Actor) -> Actor:
        self.actors.append(actor)
        return actor

    def add_object(self, obj: MapObject) -> MapObject:
        if obj.kind == ObjectKind.BARREL and obj.hp <= 0:
            obj.hp = BARREL_HP
        self.objects.append(obj)
        return obj

    def can_stand(self, x: float, y: float, radius: float = WORM_RADIUS) -> bool:
        """A worm-sized circle fits at (x, y) inside the map, above the water."""
        inside = radius <= x <= self.terrain.width - radius and radius <= y
        if not inside or y + radius > self.water_level - 4:
            return False
        if self.terrain.circle_collides(x, y, radius):
            return False
        return all(
            not w.alive or (w.x - x) ** 2 + (w.y - y) ** 2 >= (2 * radius) ** 2 for w in self.worms
        )

    # ------------------------------------------------------------- queries
    def worm_collides(self, worm: Worm, x: float, y: float) -> bool:
        kernel = native.kernel
        if kernel is None:
            return self.body_collides(worm, x, y)
        table, count, index = self._table_for(worm)
        terrain = self.terrain
        result = kernel.wk_body_collides(
            terrain.address,
            terrain.width,
            terrain.height,
            x,
            y,
            worm.radius,
            worm.x,
            worm.y,
            table,
            count,
            index,
            1 if worm.collides_with_bodies else 0,
        )
        return result != -1

    # Native kernel: worm table of (x, y, radius, flags) in self.worms order. Inside update()
    # it is built once and patched after each worm moves; elsewhere it is rebuilt per call.
    _table_live = False

    def _fill_worm_table(self) -> ctypes.Array:
        flat: list[float] = []
        for worm in self.worms:
            flags = (1.0 if worm.alive else 0.0) + (2.0 if worm.collides_with_bodies else 0.0)
            flat += (worm.x, worm.y, worm.radius, flags)
        return native.scratch.fill("worm_table", flat)

    def _table_for(self, worm: Worm) -> tuple[ctypes.Array, int, int]:
        table = native.scratch.get("worm_table", 4) if self._table_live else self._fill_worm_table()
        index = next((i for i, w in enumerate(self.worms) if w is worm), -1)
        return table, len(self.worms), index

    def _patch_worm_table(self, index: int) -> None:
        worm = self.worms[index]
        table = native.scratch.get("worm_table", 4 * len(self.worms))
        flags = (1.0 if worm.alive else 0.0) + (2.0 if worm.collides_with_bodies else 0.0)
        table[4 * index : 4 * index + 4] = (worm.x, worm.y, worm.radius, flags)

    def danger_near(self, worm: Worm, radius: float = 90.0) -> bool:
        """A live projectile (ticking or incoming) is close to the worm."""
        for p in self.projectiles:
            if p.owner is worm and p.age < 0.4:
                continue
            if (p.x - worm.x) ** 2 + (p.y - worm.y) ** 2 < radius * radius:
                return True
        return False

    @contextmanager
    def look_ahead(self, worm: Worm) -> Iterator[None]:
        """Try moves on the real worm without side effects; restores it afterwards."""
        saved: dict[str, Any] = dict(vars(worm))
        self.dry_run, self.dry_damage = True, 0
        try:
            yield
        finally:
            vars(worm).update(saved)
            self.dry_run = False

    def is_settled(self) -> bool:
        if self.projectiles or self.fires or self.actors or self.chunks:
            return False
        if any(o.alive and not o.settled for o in self.objects):
            return False
        if any(w.alive and (w.digging is not None or w.rope is not None) for w in self.worms):
            return False
        return all(w.grounded or not w.alive for w in self.worms)

    def trace_line(
        self,
        start: tuple[float, float],
        direction: tuple[float, float],
        max_range: float,
        ignore: Worm | None = None,
    ) -> tuple[float, float, bool]:
        """March a ray until it hits terrain or a worm; returns (x, y, hit)."""
        x, y = start
        dx, dy = direction
        for _ in range(int(max_range / 2)):
            x += dx * 2
            y += dy * 2
            if self.terrain.is_solid(x, y):
                return (x, y, True)
            for w in self.worms:
                close = (w.x - x) ** 2 + (w.y - y) ** 2 <= WORM_RADIUS**2
                if close and w.alive and w is not ignore:
                    return (x, y, True)
        return (x, y, False)

    # ------------------------------------------------------------ movement
    def walk(self, worm: Worm, direction: int, dt: float) -> bool:
        """Walk for dt seconds; returns False when the worm could not move at all."""
        if not worm.alive:
            return False
        worm.facing = direction
        if not worm.grounded:
            return False
        worm.walked = True
        worm.set_state(WormState.WALK)
        speed = WORM_WALK_SPEED * self.walk_factor
        if self.collision_mode == "ueberkriechen" and self._touching_worm(worm):
            speed *= CRAWL_SPEED_FACTOR
        worm.walk_progress += speed * dt
        if self.ice:
            worm.vx = direction * WORM_WALK_SPEED  # momentum: keeps sliding after letting go
        kernel = native.kernel
        if kernel is None:
            return self._walk_steps(worm, direction)
        table, count, index = self._table_for(worm)
        state = native.scratch.fill(
            "walk", [worm.x, worm.y, worm.walk_progress, 1.0 if worm.grounded else 0.0]
        )
        out = native.scratch.get("walk_out", 3)
        terrain = self.terrain
        kernel.wk_walk(
            terrain.address,
            terrain.width,
            terrain.height,
            state,
            direction,
            worm.radius,
            WORM_MAX_CLIMB,
            CRAWL_CLIMB,
            1 if self.collision_mode == "ueberkriechen" else 0,
            table,
            count,
            index,
            1 if worm.collides_with_bodies else 0,
            out,
        )
        worm.x, worm.y, worm.walk_progress = state[0], state[1], state[2]
        worm.grounded = state[3] != 0.0
        worm.walk_distance += out[1]
        if out[2]:
            worm.set_state(WormState.FALL)
        return out[0] != 0.0

    def _walk_steps(self, worm: Worm, direction: int) -> bool:
        moved = True
        while worm.walk_progress >= 1.0:
            worm.walk_progress -= 1.0
            if not self._walk_step(worm, direction):
                worm.walk_progress = 0.0
                moved = False
                break
            worm.walk_distance += 1.0
            if not worm.grounded:
                worm.walk_progress = 0.0
                worm.set_state(WormState.FALL)
                break
        return moved

    def _touching_worm(self, worm: Worm) -> bool:
        reach = 2 * WORM_RADIUS + 2
        x, y = worm.x, worm.y
        for other in self.worms:
            near = -reach < other.x - x < reach and -reach < other.y - y < reach
            if near and other is not worm and other.alive:
                return True
        return False

    def _walk_step(self, worm: Worm, direction: int) -> bool:
        nx = worm.x + direction
        if nx < WORM_RADIUS or nx > self.terrain.width - WORM_RADIUS:
            return False
        # The terrain decides how high a step is; another worm never counts as a stair.
        terrain = self.terrain
        climb = next(
            (
                c
                for c in range(WORM_MAX_CLIMB + 1)
                if not terrain.circle_collides(nx, worm.y - c, worm.radius)
            ),
            None,
        )
        if climb is None:
            return False
        blocker = self.blocking_body(worm, nx, worm.y - climb)
        if blocker is None:
            self._commit_step(worm, nx, climb, WORM_MAX_CLIMB)
            return True
        if self.collision_mode != "ueberkriechen":
            return False  # "blockieren": the other worm is a wall
        # Crawl over the other worm, but only if the ground behind it is walkable.
        beyond = blocker.x + direction * (2 * WORM_RADIUS + 2)
        if terrain.circle_collides(beyond, worm.y - WORM_MAX_CLIMB, worm.radius):
            return False
        for crawl in range(climb + 1, CRAWL_CLIMB + 1):
            if not self.worm_collides(worm, nx, worm.y - crawl):
                self._commit_step(worm, nx, crawl, CRAWL_CLIMB)
                return True
        return False

    def _commit_step(self, worm: Worm, nx: float, climb: int, max_drop: int) -> None:
        worm.x = nx
        worm.y -= climb
        for _ in range(max_drop + 1):
            if self.worm_collides(worm, worm.x, worm.y + 1):
                return
            worm.y += 1
        worm.grounded = False  # walked off a ledge

    def jump(self, worm: Worm, kind: JumpKind = JumpKind.FORWARD) -> None:
        if not (worm.alive and worm.grounded):
            return
        vx, vy = {
            JumpKind.FORWARD: JUMP_FORWARD,
            JumpKind.HIGH: JUMP_HIGH,
            JumpKind.BACKFLIP: JUMP_BACKFLIP,
        }[kind]
        strength = self.scheme.worms.jump_strength
        worm.vx = vx * worm.facing * strength
        worm.vy = vy * strength
        worm.grounded = False
        worm.slide_count = 0
        worm.set_state(
            {
                JumpKind.FORWARD: WormState.JUMP,
                JumpKind.HIGH: WormState.HIGH_JUMP,
                JumpKind.BACKFLIP: WormState.BACKFLIP,
            }[kind]
        )

    def _slide(self, worm: Worm, dt: float) -> None:
        """Ice: a grounded worm glides on, following the ground, slowing down gradually."""
        direction = 1 if worm.vx > 0 else -1
        worm.slide_progress += abs(worm.vx) * dt
        while worm.slide_progress >= 1.0:
            worm.slide_progress -= 1.0
            if not self._walk_step(worm, direction):
                worm.vx = 0.0
                worm.slide_progress = 0.0
                return
            if not worm.grounded:
                worm.set_state(WormState.FALL)
                return
        worm.vx *= ICE_FRICTION**dt
        if abs(worm.vx) <= ICE_MIN_SPEED:
            worm.vx = 0.0

    def _update_worm(self, worm: Worm, dt: float, standing: bool | None = None) -> None:
        """`standing`: precomputed result of the ground check (native batch), if known."""
        if (worm.rope is not None or worm.digging is not None) and tools.update_tools(
            self, worm, dt
        ):
            return
        worm.state_time += dt
        if worm.grounded and worm.jetpack > 0 and worm.tool_input_y > 0:
            worm.grounded = False  # jetpack take-off
            worm.set_state(WormState.FALL)
        if worm.grounded:
            walked = worm.walked
            if not walked and worm.state == WormState.WALK:
                worm.set_state(WormState.IDLE)
            worm.walked = False
            if standing is None:
                standing = self.worm_collides(worm, worm.x, worm.y + 1)
            if standing:
                if self.ice and abs(worm.vx) > ICE_MIN_SPEED and not walked:
                    self._slide(worm, dt)
                return
            worm.grounded = False
        if worm.bungee:  # left the ground (ledge, jump): the bungee catches the fall
            worm.bungee = False
            worm.rope = tools.Rope(worm.x, worm.y, tools.BUNGEE_REST, elastic=True)
            worm.set_state(WormState.ROPE)
            return
        if worm.state not in AIRBORNE_STATES:
            worm.set_state(WormState.FALL)
        if worm.jetpack > 0:
            tools.jetpack_thrust(self, worm, dt)
        worm.vy += self.gravity * dt
        if worm.parachute and worm.vy > PARACHUTE_SPEED:
            worm.vy = PARACHUTE_SPEED
            worm.vx += (self.wind * PARACHUTE_DRIFT - worm.vx) * min(1.0, 3 * dt)
        dx, dy = worm.vx * dt, worm.vy * dt
        steps = max(1, math.ceil(max(abs(dx), abs(dy))))
        sx, sy = dx / steps, dy / steps
        kernel = native.kernel
        if kernel is not None:
            state = native.scratch.fill("fly", [worm.x, worm.y])
            hit = native.scratch.get("fly_hit", 2)
            table, count, index = self._table_for(worm)
            terrain = self.terrain
            contact = kernel.wk_fly(
                terrain.address,
                terrain.width,
                terrain.height,
                state,
                sx,
                sy,
                steps,
                worm.radius,
                table,
                count,
                index,
                1 if worm.collides_with_bodies else 0,
                hit,
            )
            worm.x, worm.y = state[0], state[1]
            if contact:
                self._resolve_worm_contact(worm, hit[0], hit[1])
            self._check_out_of_world(worm)
            return
        for _ in range(steps):
            nx, ny = worm.x + sx, worm.y + sy
            if not self.worm_collides(worm, nx, ny):
                worm.x, worm.y = nx, ny
                continue
            self._resolve_worm_contact(worm, nx, ny)
            break
        self._check_out_of_world(worm)

    def _resolve_worm_contact(self, worm: Worm, nx: float, ny: float) -> None:
        other = None
        if self.terrain.circle_collides(nx, ny, worm.radius):
            normal_x, normal_y = self.terrain.normal_at(nx, ny, WORM_RADIUS + 2)
        else:
            other = self.blocking_body(worm, nx, ny)
            dx, dy = (worm.x - other.x, worm.y - other.y) if other else (0.0, -1.0)
            length = dmath.hypot(dx, dy) or 1.0
            normal_x, normal_y = dx / length, dy / length
        speed = worm.speed
        worms = self.scheme.worms
        if worms.fall_damage and normal_y < -0.55 and speed > FALL_DAMAGE_SPEED:
            factor = FALL_DAMAGE_PER_SPEED * worms.fall_damage_factor
            self.damage_worm(worm, round((speed - FALL_DAMAGE_SPEED) * factor), "fall")
        if other is not None and normal_y < -0.3 and worm.slide_count < 3:
            # Landed on another worm: slide off sideways so worms never stack up.
            worm.slide_count += 1
            side = 1 if worm.x > other.x else -1 if worm.x < other.x else worm.facing
            worm.vx = side * SLIDE_SPEED
            worm.vy = -60.0
            return
        if other is not None and normal_y >= -0.3:
            # Side contact with another worm: keep only the tangential part of the motion,
            # so worms glide past each other instead of bouncing (e.g. high jump from contact).
            dot = worm.vx * normal_x + worm.vy * normal_y
            if dot < 0:
                worm.vx -= dot * normal_x
                worm.vy -= dot * normal_y
            return
        on_floor = normal_y < -0.55 or self.worm_collides(worm, worm.x, worm.y + 1)
        if on_floor and speed < LANDING_SPEED:
            worm.vx = worm.vx * 0.6 if self.ice else 0.0
            worm.vy = 0.0
            worm.grounded = True
            worm.slide_count = 0
            worm.parachute = False
            worm.set_state(WormState.IDLE)
            return
        dot = worm.vx * normal_x + worm.vy * normal_y
        if dot < 0:
            worm.vx -= 2 * dot * normal_x
            worm.vy -= 2 * dot * normal_y
        worm.vx *= WORM_BOUNCE
        worm.vy *= WORM_BOUNCE

    def _check_out_of_world(self, worm: Worm) -> None:
        out_sideways = worm.x < -60 or worm.x > self.terrain.width + 60
        if worm.y - WORM_RADIUS > self.water_level or out_sideways:
            worm.hp = 0
            worm.alive = False
            worm.grounded = False
            worm.set_state(WormState.DROWNED)
            if not self.dry_run:
                source = worm.last_source or "water"
                y = min(worm.y, self.water_level)
                self.bus.emit(WormDrowned(worm, worm.x, y, source, worm.last_attacker))

    # ------------------------------------------------------------ explosions
    def explode(
        self,
        x: float,
        y: float,
        radius: float,
        damage: int,
        knockback: float = 1.0,
        source: str = "",
        attacker: Worm | None = None,
    ) -> None:
        """Blast at (x, y). Map objects it sets off explode afterwards, in a fixed order.

        `source` and `attacker` only feed statistics and events (who hurt whom with what).
        """
        self._queue_blast((x, y, radius, damage, knockback, source, attacker), 0)

    def _queue_blast(
        self, blast: tuple[float, float, float, int, float, str, Worm | None], chain: int
    ) -> None:
        self._blasts.append(blast)
        if self._blasting:
            self._chain += chain
            return
        self._blasting = True
        self._chain = chain
        try:
            while self._blasts:
                self._blast(*self._blasts.pop(0))
        finally:
            self._blasting = False
        if self._chain >= 2:
            self.bus.emit(ChainReaction(self._chain, blast[0], blast[1]))

    def _blast(
        self,
        x: float,
        y: float,
        radius: float,
        damage: int,
        knockback: float,
        source: str,
        attacker: Worm | None,
    ) -> None:
        if not self.scheme.terrain.indestructible:
            self.terrain.carve_circle(x, y, radius)
        self.bus.emit(Explosion(x, y, radius, damage))
        self.rebuild_grid()
        reach = radius + WORM_RADIUS
        for body in self.bodies_in_radius(x, y, radius):
            body.wake()
            if not isinstance(body, (Worm, MapObject)):
                continue
            dx, dy = body.x - x, body.y - y
            distance = dmath.hypot(dx, dy)
            if distance >= reach:
                continue
            factor = min(1.0, (reach - distance) / radius)
            if isinstance(body, Worm):
                self.damage_worm(body, max(1, round(damage * factor)), source, attacker)
            else:
                self._hit_object(body, damage * factor, attacker)
                if not body.alive:
                    continue
            if distance < 1e-6:
                dx, dy, distance = 0.0, -1.0, 1.0
            strength = 420 * factor * knockback / body.mass
            body.vx += dx / distance * strength
            body.vy += dy / distance * strength - 140 * factor * knockback
            if isinstance(body, Worm):
                body.grounded = False

    def _hit_object(self, obj: MapObject, damage: float, attacker: Worm | None = None) -> None:
        if obj.kind == ObjectKind.BARREL:
            obj.hp -= max(1, round(damage))
            if obj.hp <= 0:
                self.detonate(obj, attacker)
        elif obj.kind == ObjectKind.CRATE or not obj.dud:
            self.detonate(obj, attacker)

    def detonate(self, obj: MapObject, attacker: Worm | None = None) -> None:
        """Explode a map object (queued behind the blast that is being processed)."""
        if not obj.alive:
            return
        obj.alive = False
        obj.fuse = None
        radius, damage = {
            ObjectKind.MINE: MINE_BLAST,
            ObjectKind.BARREL: BARREL_BLAST,
            ObjectKind.CRATE: CRATE_BLAST,
        }[obj.kind]
        if obj.kind == ObjectKind.BARREL:
            self.spawn_fires(obj.x, obj.y - 4, BARREL_FIRES)
        blast = (obj.x, obj.y, radius, damage, 1.0, obj.kind.value, attacker or obj.owner)
        self._queue_blast(blast, 1)

    def spawn_fires(
        self,
        x: float,
        y: float,
        count: int,
        speed: float = 160.0,
        source: str = "fire",
        attacker: Worm | None = None,
    ) -> None:
        low, high = FIRE_LIFE
        for i in range(count):
            angle = -dmath.PI / 2 + (i - (count - 1) / 2) * 0.45
            push = speed * (0.6 + 0.4 * self.rng.random())
            fire = Fire(x, y, self.rng.uniform(low, high), dmath.cos(angle) * push)
            fire.vy = dmath.sin(angle) * push
            fire.source, fire.attacker = source, attacker
            self.fires.append(fire)

    def damage_worm(
        self, worm: Worm, amount: int, source: str = "", attacker: Worm | None = None
    ) -> None:
        if amount <= 0 or not worm.alive:
            return
        if self.dry_run:
            self.dry_damage += amount
            return
        worm.hp -= amount
        worm.damage_taken += amount
        worm.last_source, worm.last_attacker = source, attacker
        self.bus.emit(Damage(worm, amount, worm.x, worm.y - 20, source, attacker))

    def kill_worm(self, worm: Worm) -> None:
        """Remove a worm whose health has run out (with a small blast like the original)."""
        worm.alive = False
        worm.hp = 0
        worm.set_state(WormState.DEAD)
        self.bus.emit(WormDied(worm, worm.x, worm.y, worm.last_source, worm.last_attacker))
        self.explode(worm.x, worm.y, 18, 8, source="death")

    # -------------------------------------------------------------- update
    def _finish_projectile(self, p: Projectile, result: str | None) -> None:
        if result == "explode":
            p.alive = False
            source = p.weapon_key.split(":")[0]
            if not apply_impact(self, p, source):
                self.explode(
                    p.x, p.y, p.explosion_radius, p.damage, source=source, attacker=p.owner
                )
            if p.cluster is not None:
                self.add_projectile_children(p)
        elif result == "gone":
            p.alive = False
            if p.y > self.water_level:
                self.bus.emit(Splash(p.x, self.water_level))

    def add_projectile_children(self, p: Projectile) -> list[Projectile]:
        """Cluster weapons: throw the children into an upward fan (deterministic)."""
        spec = p.cluster
        assert spec is not None
        children = []
        for i in range(spec.count):
            t = (i + 0.5) / spec.count - 0.5
            angle = -dmath.PI / 2 + t * 2 * spec.spread * 0.5
            speed = spec.speed * (0.7 + 0.3 * ((i * 7) % spec.count) / max(1, spec.count - 1))
            child = Projectile(
                f"{p.weapon_key}:child",
                x=p.x,
                y=p.y - 2,
                vx=dmath.cos(angle) * speed + p.vx * 0.1,
                vy=dmath.sin(angle) * speed,
                explosion_radius=spec.radius,
                damage=spec.damage,
                fuse=None if spec.fuse is None else spec.fuse + 0.15 * (i % 3),
                bounce=spec.bounce,
                owner=p.owner,
                age=0.3,  # children may hit their owner right away
            )
            children.append(self.add_projectile(child))
        return children

    def _step_projectiles_native(self, targets: list[Any], dt: float) -> None:
        """Same order and semantics as the Python loop, but one kernel call per explosion."""
        kernel = native.kernel
        assert kernel is not None
        terrain = self.terrain
        start = 0
        while start < len(self.projectiles):
            batch = self.projectiles  # explosions may append projectiles (clusters): re-pack
            targets = [t for t in targets if t.alive]  # explosions may destroy objects
            owners = {id(t): i for i, t in enumerate(targets)}
            flat: list[float] = []
            for p in batch[start:]:
                flat += native.pack_projectile(p, owners.get(id(p.owner), -1))
            states = native.scratch.fill("projectiles", flat)
            worms = native.scratch.fill("worms", [value for t in targets for value in (t.x, t.y)])
            count = len(batch) - start
            code = kernel.wk_step_projectiles(
                terrain.address,
                terrain.width,
                terrain.height,
                states,
                0,
                count,
                self.wind,
                self.wind_acceleration,
                self.gravity,
                dt,
                self.water_level,
                worms,
                len(targets),
            )
            ended, result = divmod(code, 4)
            stepped = min(ended + 1, count)
            for offset in range(stepped):
                native.unpack_projectile(batch[start + offset], states, offset * native.P_LEN)
            if ended >= count:
                return
            self._finish_projectile(batch[start + ended], native.RESULT_NAMES[result])
            start += ended + 1

    def update(self, dt: float) -> None:
        for p in self.projectiles:
            if p.homing_target is not None:
                steer_projectile(p, self, dt)
        targets = self.hit_targets()
        if native.kernel is not None:
            self._step_projectiles_native(targets, dt)
        else:
            for p in self.projectiles:
                targets = [t for t in targets if t.alive]
                self._finish_projectile(p, step_projectile(p, self, targets, dt))
        self.projectiles = [p for p in self.projectiles if p.alive]
        if self.actors:
            update_actors(self, dt)
        self._update_worms(dt)
        self._drown_resting()
        self._update_objects(dt)
        self._update_fires(dt)
        self._collapse()
        if self.chunks:
            self._update_chunks(dt)

    # ---------------------------------------------------------- terrain collapse (13)
    def _collapse(self) -> None:
        """Cut loose chunks out of the grid around this step's craters (plan 2, B.4.2)."""
        terrain = self.terrain
        craters = terrain.craters
        if not craters:
            return
        terrain.craters = []
        mode = self.collapse_override or self.scheme.terrain.collapse
        if mode == "aus" or self.dry_run:
            return
        limit = COLLAPSE_SMALL if mode == "klein" else COLLAPSE_MAX_PIXELS
        seeds: list[tuple[int, int]] = []
        for cx, cy, radius in craters:
            seeds += [(int(cx + dx), int(cy + dy)) for dx, dy in _seed_ring(radius)]
        for cells in terrain.find_loose(seeds, limit):
            self._loosen(cells)

    def _loosen(self, cells: list[int]) -> None:
        terrain = self.terrain
        width = terrain.width
        x0, y0, x1, y1 = terrain.remove_cells(cells)
        chunk_width, chunk_height = x1 - x0, y1 - y0
        mask = bytearray(chunk_width * chunk_height)
        for cell in cells:
            mask[(cell // width - y0) * chunk_width + cell % width - x0] = 1
        chunk = Chunk(
            bytes(mask), chunk_width, chunk_height, float(x0), float(y0), x0, y0, len(cells)
        )
        self.chunks.append(chunk)
        self.bus.emit(ChunkLoosened(chunk))
        for obj in self.objects:  # barrels, mines and crates on top notice the missing ground
            if x0 - 20 <= obj.x <= x1 + 20 and y0 - 30 <= obj.y <= y1 + 10:
                obj.wake()

    def _update_chunks(self, dt: float) -> None:
        for chunk in self.chunks:
            chunk.vy = min(CHUNK_MAX_SPEED, max(0.0, chunk.vy + self.gravity * dt))
            distance = chunk.vy * dt
            steps = int(distance / 2) + 1
            for _ in range(steps):
                new_y = chunk.y + distance / steps
                if self._chunk_blocked(chunk, new_y):
                    self._land_chunk(chunk)
                    break
                old_y, chunk.y = chunk.y, new_y
                self._chunk_hits(chunk, old_y)
                if chunk.y > self.water_level:
                    chunk.alive = False
                    self.bus.emit(Splash(chunk.x + chunk.width / 2, self.water_level))
                    break
        self.chunks = [c for c in self.chunks if c.alive]

    def _chunk_blocked(self, chunk: Chunk, top: float) -> bool:
        """Would the chunk overlap solid ground with its top-left corner at height `top`?"""
        data, width, height = self.terrain.data, self.terrain.width, self.terrain.height
        left, y0 = int(chunk.x), int(top)
        for column, bottom in enumerate(chunk.bottoms):
            if bottom < 0:
                continue
            x, y = left + column, y0 + bottom + 1
            if y >= height:
                return True
            if 0 <= x < width and y >= 0 and data[y * width + x]:
                return True
        return False

    def _chunk_hits(self, chunk: Chunk, old_y: float) -> None:
        """A falling chunk strikes worms below it: damage by speed, pushed aside."""
        for worm in self.worms:
            if not worm.alive or id(worm) in chunk.hit:
                continue
            column = int(worm.x - chunk.x)
            if not 0 <= column < chunk.width or chunk.bottoms[column] < 0:
                continue
            bottom = chunk.bottoms[column] + 1
            before, after = old_y + bottom, chunk.y + bottom
            top = worm.y - WORM_RADIUS
            if before <= top + WORM_RADIUS and after >= top:
                chunk.hit.add(id(worm))
                damage = min(CHUNK_MAX_DAMAGE, round(chunk.vy * CHUNK_DAMAGE_PER_SPEED))
                self.damage_worm(worm, damage, "erdrutsch")
                side = -1 if worm.x < chunk.x + chunk.width / 2 else 1
                worm.vx, worm.vy = side * CHUNK_PUSH, -120.0
                worm.grounded = False
                worm.set_state(WormState.FALL)

    def _land_chunk(self, chunk: Chunk) -> None:
        x0, y0 = int(chunk.x), int(chunk.y)
        origin = (chunk.origin_x, chunk.origin_y)
        self.terrain.stamp(chunk.mask, chunk.width, chunk.height, x0, y0, origin)
        chunk.alive = False
        self.bus.emit(ChunkLanded(chunk, x0, y0))
        for worm in self.worms:  # never leave a worm buried in the landed piece
            if not worm.alive or not (x0 - WORM_RADIUS <= worm.x <= x0 + chunk.width + WORM_RADIUS):
                continue
            lift = 0
            while lift < chunk.height + WORM_RADIUS and self.terrain.circle_collides(
                worm.x, worm.y - lift, WORM_RADIUS
            ):
                lift += 1
            if lift:
                worm.y -= lift
                worm.grounded = False

    def _drown_resting(self) -> None:
        """Rising water also takes worms and objects that stand still."""
        water = self.water_level
        for worm in self.worms:
            if worm.alive and worm.grounded and worm.y - WORM_RADIUS > water:
                self._check_out_of_world(worm)
        for obj in self.objects:
            if obj.alive and obj.y - obj.radius > water:
                obj.alive = False
                self.bus.emit(Splash(obj.x, water))

    def _update_worms(self, dt: float) -> None:
        if native.kernel is None:
            for worm in self.worms:
                if worm.alive:
                    self._update_worm(worm, dt)
                    worm.tool_input_x, worm.tool_input_y = 0, 0.0
            return
        kernel = native.kernel
        table = self._fill_worm_table()
        count = len(self.worms)
        mask = native.scratch.get("ground_mask", count)
        terrain = self.terrain
        kernel.wk_ground_mask(terrain.address, terrain.width, terrain.height, table, count, mask)
        self._table_live = True
        moved = False  # once a worm moved, later ground checks must be recomputed
        try:
            for index, worm in enumerate(self.worms):
                if not worm.alive:
                    continue
                before = (worm.x, worm.y, worm.alive)
                self._update_worm(worm, dt, None if moved else mask[index] == 1.0)
                worm.tool_input_x, worm.tool_input_y = 0, 0.0
                if (worm.x, worm.y, worm.alive) != before:
                    moved = True
                    self._patch_worm_table(index)
        finally:
            self._table_live = False

    # ------------------------------------------------------------- map objects
    def _update_objects(self, dt: float) -> None:
        if not self.objects:
            return
        objects = self.scheme.objects
        for obj in list(self.objects):
            if not obj.alive:
                continue
            if obj.kind == ObjectKind.MINE:
                self._update_mine(obj, dt, objects.mine_fuse, objects.mine_dud_chance)
            elif obj.kind == ObjectKind.CRATE:
                self._check_crate_pickup(obj)
            if obj.alive:
                self._move_object(obj, dt)
        self.objects = [o for o in self.objects if o.alive]

    def _update_mine(self, mine: MapObject, dt: float, fuse: float, dud_chance: float) -> None:
        if mine.dud:
            return
        if mine.arm_time > 0:
            mine.arm_time -= dt
        if mine.fuse is not None:
            mine.fuse -= dt
            if mine.fuse <= 0:
                if self.rng.random() < dud_chance:
                    mine.fuse = None
                    mine.dud = True
                    self.bus.emit(MineDud(mine.x, mine.y))
                else:
                    self.detonate(mine)
            return
        if mine.arm_time > 0:
            return
        reach_sq = MINE_TRIGGER_RADIUS * MINE_TRIGGER_RADIUS
        for worm in self.worms:
            if worm.alive and (worm.x - mine.x) ** 2 + (worm.y - mine.y) ** 2 <= reach_sq:
                mine.fuse = fuse  # a ticking mine keeps the world unsettled
                self.bus.emit(MineTriggered(mine.x, mine.y))
                if fuse <= 0:
                    self.detonate(mine)
                return

    def _check_crate_pickup(self, crate: MapObject) -> None:
        reach = crate.radius + WORM_RADIUS + 2
        for worm in self.worms:
            if worm.alive and (worm.x - crate.x) ** 2 + (worm.y - crate.y) ** 2 <= reach * reach:
                crate.alive = False
                content = crate.content
                if content is not None and content.kind == "falle":
                    crate.alive = True
                    self.detonate(crate)
                    return
                if content is not None and content.kind == "gesundheit":
                    worm.hp += content.amount
                if self.crate_handler is not None:
                    self.crate_handler(worm, crate)
                label = content.label() if content is not None else "Leer"
                self.bus.emit(CrateCollected(worm, label, crate.x, crate.y))
                return

    def _move_object(self, obj: MapObject, dt: float) -> None:
        terrain = self.terrain
        if obj.asleep:
            if terrain.circle_collides(obj.x, obj.y + 1, obj.radius):
                return
            obj.asleep = False
        obj.vy += self.gravity * dt
        if obj.parachute and obj.vy > CRATE_PARACHUTE_SPEED:
            obj.vy = CRATE_PARACHUTE_SPEED
            obj.vx = self.wind * PARACHUTE_DRIFT * 0.5
        dx, dy = obj.vx * dt, obj.vy * dt
        steps = max(1, math.ceil(max(abs(dx), abs(dy))))
        sx, sy = dx / steps, dy / steps
        for _ in range(steps):
            nx, ny = obj.x + sx, obj.y + sy
            if not terrain.circle_collides(nx, ny, obj.radius):
                obj.x, obj.y = nx, ny
                continue
            normal_x, normal_y = terrain.normal_at(nx, ny, int(obj.radius) + 2)
            dot = obj.vx * normal_x + obj.vy * normal_y
            if dot < 0:
                obj.vx -= 2 * dot * normal_x
                obj.vy -= 2 * dot * normal_y
            obj.vx *= OBJECT_BOUNCE
            obj.vy *= OBJECT_BOUNCE
            slow = math.sqrt(obj.vx * obj.vx + obj.vy * obj.vy) < 40
            # Rest on floors, and also when slow and wedged (V-shaped gaps, steep slopes).
            if slow and (normal_y < -0.5 or terrain.circle_collides(obj.x, obj.y + 1, obj.radius)):
                obj.vx = obj.vy = 0.0
                obj.asleep = True
                obj.parachute = False
            break
        if obj.y - obj.radius > self.water_level or not -60 < obj.x < terrain.width + 60:
            obj.alive = False
            self.bus.emit(Splash(obj.x, self.water_level))

    def place_objects(self, kind: ObjectKind, count: int, clearance: float) -> list[MapObject]:
        """Scatter objects on solid ground, at least `clearance` px away from every worm."""
        placed: list[MapObject] = []
        terrain = self.terrain
        for _ in range(count * 200):
            if len(placed) == count:
                break
            x = self.rng.uniform(30, terrain.width - 30)
            top = terrain.surface_y(x, self.rng.choice([0, self.rng.randint(0, terrain.height)]))
            if top is None or top > self.water_level - 20:
                continue
            obj = MapObject(kind, x=x, y=top - 7.0, radius=6.0)
            if terrain.circle_collides(obj.x, obj.y, obj.radius):
                continue
            if any((w.x - x) ** 2 + (w.y - obj.y) ** 2 < clearance * clearance for w in self.worms):
                continue
            spacing = 3 * obj.radius
            if any((o.x - x) ** 2 + (o.y - obj.y) ** 2 < spacing * spacing for o in self.objects):
                continue
            obj.asleep = True
            placed.append(self.add_object(obj))
        return placed

    def lay_mine(self, x: float, y: float, owner: Worm | None = None) -> MapObject:
        mine = MapObject(ObjectKind.MINE, x=x, y=y, arm_time=MINE_ARM_TIME, owner=owner)
        return self.add_object(mine)

    # ------------------------------------------------------------------- fire
    def _update_fires(self, dt: float) -> None:
        if not self.fires:
            return
        terrain = self.terrain
        for fire in self.fires:
            fire.life -= dt
            if fire.grounded and not terrain.is_solid(fire.x, fire.y + 2):
                fire.grounded = False
            if not fire.grounded:
                fire.vy += self.gravity * dt
                dx, dy = fire.vx * dt, fire.vy * dt
                steps = max(1, math.ceil(max(abs(dx), abs(dy))))
                for _ in range(steps):
                    nx, ny = fire.x + dx / steps, fire.y + dy / steps
                    if terrain.is_solid(nx, ny + 1):
                        fire.grounded = True
                        fire.vx = fire.vy = 0.0
                        break
                    fire.x, fire.y = nx, ny
            if fire.y > self.water_level or not 0 <= fire.x < terrain.width:
                fire.life = 0.0
                continue
            fire.tick -= dt
            if fire.tick <= 0:
                fire.tick = FIRE_TICK
                self._burn(fire)
        self.fires = [f for f in self.fires if f.life > 0]

    def _burn(self, fire: Fire) -> None:
        reach_sq = (FIRE_RADIUS + WORM_RADIUS) ** 2
        for worm in self.worms:
            if worm.alive and (worm.x - fire.x) ** 2 + (worm.y - fire.y) ** 2 <= reach_sq:
                self.damage_worm(worm, FIRE_DAMAGE, fire.source, fire.attacker)
        for obj in self.objects:
            close = (obj.x - fire.x) ** 2 + (obj.y - fire.y) ** 2 <= (FIRE_RADIUS + obj.radius) ** 2
            if obj.alive and close and obj.kind == ObjectKind.BARREL:
                self.explode_object_by_fire(obj)

    def explode_object_by_fire(self, barrel: MapObject) -> None:
        barrel.hp -= FIRE_DAMAGE * 3
        if barrel.hp <= 0:
            self.detonate(barrel)
