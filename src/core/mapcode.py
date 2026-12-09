"""Map codes like `INSEL-4821-SCHNELL-K`: share a map + scheme without files (plan B.7).

Format: KARTE-SEED-SCHEMA-PRÜFZEICHEN
- KARTE: `INSEL` for the generator, otherwise the name of a bundled PNG map (ASCII, upper case).
- SEED: 0..999999.
- SCHEMA: name of a bundled scheme, or `X` + Base32 of the zlib-compressed changes compared with
  the standard scheme.
- PRÜFZEICHEN: CRC32 of the rest modulo 32 as one Base32 character (catches typos).
Upper/lower case does not matter.
"""

import base64
import json
import zlib
from dataclasses import dataclass
from typing import Any

from src.core.scheme import GameScheme

GENERATOR = "INSEL"
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
MAX_SEED = 999_999
_UMLAUTS = str.maketrans({"Ä": "AE", "Ö": "OE", "Ü": "UE", "ß": "SS", " ": "_"})


class MapCodeError(ValueError):
    pass


@dataclass
class DecodedCode:
    map_name: str
    seed: int
    scheme: GameScheme


def token(name: str) -> str:
    cleaned = name.upper().translate(_UMLAUTS)
    return "".join(c for c in cleaned if c.isalnum() or c == "_")


def _diff(scheme: GameScheme) -> dict[str, Any]:
    base = GameScheme().to_dict()
    data = scheme.to_dict()
    changes: dict[str, Any] = {}
    for group, values in data.items():
        if group in ("version", "name"):
            continue
        if isinstance(values, dict):
            for key, value in values.items():
                if base.get(group, {}).get(key) != value:
                    changes.setdefault(group, {})[key] = value
    return changes


def _check(body: str) -> str:
    return ALPHABET[zlib.crc32(body.encode()) % 32]


def encode(
    map_name: str, seed: int, scheme: GameScheme, bundled: dict[str, str], generator_name: str
) -> str:
    """`bundled`: token -> name of the bundled schemes; `generator_name`: the random map name."""
    if not 0 <= seed <= MAX_SEED:
        raise MapCodeError("Seed außerhalb von 0–999999")
    map_token = GENERATOR if map_name == generator_name else token(map_name)
    scheme_token = token(scheme.name)
    if scheme_token not in bundled or _diff(scheme) != _diff(_named(bundled[scheme_token])):
        packed = zlib.compress(json.dumps(_diff(scheme), separators=(",", ":")).encode(), 9)
        scheme_token = "X" + base64.b32encode(packed).decode().rstrip("=")
    body = f"{map_token}-{seed}-{scheme_token}"
    return f"{body}-{_check(body)}"


def _named(name: str) -> GameScheme:
    from src.core.scheme import load_scheme_by_name

    return load_scheme_by_name(name)


def decode(code: str, maps: list[str], bundled: dict[str, str], generator_name: str) -> DecodedCode:
    """Parse a code; `maps` are the selectable map names. Raises MapCodeError with a German text."""
    parts = code.strip().upper().replace(" ", "").split("-")
    if len(parts) != 4:
        raise MapCodeError("Ein Code hat vier Teile, z. B. INSEL-4821-STANDARD-K")
    map_token, seed_text, scheme_token, check = parts
    body = f"{map_token}-{seed_text}-{scheme_token}"
    if check != _check(body):
        raise MapCodeError("Prüfzeichen passt nicht: Tippfehler?")
    if not seed_text.isdigit() or int(seed_text) > MAX_SEED:
        raise MapCodeError("Ungültiger Seed")
    if map_token == GENERATOR:
        map_name = generator_name
    else:
        names = {token(m): m for m in maps}
        if map_token not in names:
            raise MapCodeError(f"Karte {map_token} ist hier nicht vorhanden")
        map_name = names[map_token]
    if scheme_token.startswith("X") and scheme_token not in bundled:
        padded = scheme_token[1:] + "=" * (-len(scheme_token[1:]) % 8)
        try:
            changes = json.loads(zlib.decompress(base64.b32decode(padded)))
        except (ValueError, zlib.error) as error:
            raise MapCodeError("Schema-Teil ist beschädigt") from error
        data = GameScheme().to_dict()
        for group, values in changes.items():
            if isinstance(data.get(group), dict) and isinstance(values, dict):
                if group == "weapons":
                    for key, options in values.items():
                        data["weapons"].setdefault(key, {}).update(options)
                else:
                    data[group].update(values)
        data["name"] = "Code-Schema"
        scheme = GameScheme.from_dict(data)
    elif scheme_token in bundled:
        scheme = _named(bundled[scheme_token])
    else:
        raise MapCodeError(f"Schema {scheme_token} ist hier nicht vorhanden")
    return DecodedCode(map_name, int(seed_text), scheme)


def bundled_schemes() -> dict[str, str]:
    """Token -> name of the schemes shipped with the game (codes may name them directly)."""
    from src.core.scheme import bundled_schemes_dir, list_schemes

    root = bundled_schemes_dir().resolve()
    result = {}
    for name, path in list_schemes().items():
        if name == "Standard" or (path != path.__class__() and root in path.resolve().parents):
            result[token(name)] = name
    return result
