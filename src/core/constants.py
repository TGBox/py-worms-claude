"""Fixed simulation constants. Everything a player may tune lives in `GameScheme` instead."""

# Default world size for generated maps (PNG maps are scaled to it)
WORLD_WIDTH = 2000
WORLD_HEIGHT = 1000

# Physics base values (scaled by scheme multipliers where noted)
GRAVITY = 600.0  # px / s^2, scaled by scheme.environment.gravity
WIND_ACCELERATION = 140.0  # px / s^2 at wind 1.0, scaled by scheme.environment.wind_max

# Worms
WORM_RADIUS = 7
WORM_WALK_SPEED = 55.0  # px / s
WORM_MAX_CLIMB = 6  # px a worm can step up while walking
# Jump start velocities (x relative to facing, y), scaled by scheme.worms.jump_strength
JUMP_FORWARD = (130.0, -230.0)
JUMP_HIGH = (25.0, -330.0)
JUMP_BACKFLIP = (-45.0, -400.0)  # highest jump, only a short hop backwards
DOUBLE_TAP_WINDOW = 0.25  # seconds to wait for a second jump key press (backflip)
# Crawling over other worms (collision mode "ueberkriechen")
CRAWL_CLIMB = 2 * WORM_RADIUS + 2  # px a worm may climb when the obstacle is another worm
CRAWL_SPEED_FACTOR = 0.5
SLIDE_SPEED = 90.0  # sideways push when landing on another worm
WORM_BOUNCE = 0.35
FALL_DAMAGE_SPEED = 420.0  # landing speed (px/s) above which fall damage applies
FALL_DAMAGE_PER_SPEED = 0.1  # hp per px/s above the threshold, scaled by the scheme factor
LANDING_SPEED = 170.0
ICE_FRICTION = 0.25  # share of the sliding speed left after one second on ice
ICE_MIN_SPEED = 6.0

# Shooting
MAX_SHOT_SPEED = 900.0  # px / s at full power
CHARGE_TIME = 1.3  # seconds from zero to full power
AIM_SPEED = 1.6  # rad / s
AIM_MIN = -1.45  # rad, relative to the horizon (negative = down)
AIM_MAX = 1.45
PROJECTILE_MAX_AGE = 20.0

# Weapons (wave 1)
HOMING_DELAY = 0.5  # s of free flight before a homing missile starts steering
HOMING_TURN_RATE = 3.2  # rad / s (balance 3b: 4.5 hit almost always)
HOMING_SPEED = 520.0  # px / s while steering
PARACHUTE_SPEED = 70.0  # px / s maximum descent with an open parachute
PARACHUTE_DRIFT = 40.0  # px / s sideways at wind 1.0
TOOL_ANGLES = 8  # girder rotation steps over 180 degrees
GIRDER_REACH = 170.0  # px from the worm to the girder centre

# Map objects (Phase 3)
MINE_TRIGGER_RADIUS = 24.0  # px between mine and worm centre that starts the fuse
MINE_ARM_TIME = 1.5  # s before a freshly laid mine reacts to worms
MINE_BLAST = (40.0, 45)  # radius, damage
BARREL_BLAST = (52.0, 40)
BARREL_HP = 25
BARREL_FIRES = 6
CRATE_BLAST = (34.0, 30)
CRATE_PARACHUTE_SPEED = 85.0
OBJECT_BOUNCE = 0.3
FIRE_LIFE = (3.0, 5.0)  # s, random range
FIRE_RADIUS = 11.0  # px around a flame that hurts worms
FIRE_TICK = 0.4  # s between damage ticks of one flame
FIRE_DAMAGE = 3
SPAWN_CLEARANCE = 60.0  # px between map objects placed at start and any worm

# Turn flow
SETTLE_MIN_TIME = 0.6
SIM_DT = 1 / 60  # fixed simulation step used by the game loop, replays and tests

DEFAULT_WORM_NAMES = (
    "Boggy",
    "Spadge",
    "Clagnut",
    "Kurt",
    "Heinz",
    "Lotte",
    "Grete",
    "Fritz",
    "Elsa",
    "Paule",
    "Bruno",
    "Wilma",
    "Ida",
    "Otto",
    "Rudi",
    "Frieda",
)

# Terrain collapse (plan 2, phase 13)
COLLAPSE_SMALL = 2500  # px: largest falling chunk with "Erdrutsch: Klein"
COLLAPSE_MAX_PIXELS = 20000  # px: largest falling chunk with "Erdrutsch: Voll"
COLLAPSE_SEED_SPACING = 6.0  # px between flood-fill seeds on the ring around a crater
CHUNK_MAX_SPEED = 900.0  # px/s
CHUNK_MAX_DAMAGE = 40
CHUNK_DAMAGE_PER_SPEED = 0.05  # hp per px/s of the falling chunk
CHUNK_PUSH = 160.0  # px/s sideways for a worm hit by a chunk
