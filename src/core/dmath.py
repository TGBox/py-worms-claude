"""Platform-independent trigonometry for the simulation (see ADR-0010).

`math.sin`, `math.cos` and `math.atan2` come from the C library of the operating system and may
differ in the last bit between Windows, Linux and macOS. Saved matches, replays and turn files
must play out identically everywhere, so the simulation uses these functions instead. They only
use +, -, *, / and sqrt, which IEEE 754 defines exactly. Accuracy is about 1e-15.
"""

import math

PI = 3.141592653589793
TWO_PI = 6.283185307179586
HALF_PI = 1.5707963267948966

# 1/(2k+1)! with alternating signs, for sin on [-pi/2, pi/2] (Horner, x^1 .. x^21)
_SIN = (
    1.0,
    -1.0 / 6,
    1.0 / 120,
    -1.0 / 5040,
    1.0 / 362880,
    -1.0 / 39916800,
    1.0 / 6227020800,
    -1.0 / 1307674368000,
    1.0 / 355687428096000,
    -1.0 / 121645100408832000,
    1.0 / 51090942171709440000,
)


def sin(x: float) -> float:
    x = x - TWO_PI * float(round(x / TWO_PI))  # now in [-pi, pi]
    if x > HALF_PI:
        x = PI - x
    elif x < -HALF_PI:
        x = -PI - x
    x2 = x * x
    total = 0.0
    for coefficient in reversed(_SIN):
        total = total * x2 + coefficient
    return total * x


def cos(x: float) -> float:
    return sin(x + HALF_PI)


def _atan_small(z: float) -> float:
    """atan for |z| <= 0.2 (Taylor series)."""
    z2 = z * z
    total = 0.0
    for k in range(14, -1, -1):
        total = total * z2 + (1.0 if k % 2 == 0 else -1.0) / (2 * k + 1)
    return total * z


def atan(z: float) -> float:
    if z < 0:
        return -atan(-z)
    if z > 1.0:
        return HALF_PI - atan(1.0 / z)
    # atan(z) = 2 atan(z / (1 + sqrt(1 + z^2))), applied twice: |z| <= 0.2
    for _ in range(2):
        z = z / (1.0 + math.sqrt(1.0 + z * z))
    return 4.0 * _atan_small(z)


def atan2(y: float, x: float) -> float:
    if x > 0:
        return atan(y / x)
    if x < 0:
        return atan(y / x) + (PI if y >= 0 else -PI)
    if y > 0:
        return HALF_PI
    if y < 0:
        return -HALF_PI
    return 0.0


def hypot(x: float, y: float) -> float:
    return math.sqrt(x * x + y * y)
