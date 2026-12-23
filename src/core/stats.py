"""Match statistics from the event bus: per weapon, per team and per turn (see plan B.7).

Feeds the turn summary, the tournament tool, team statistics and achievements.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from src.core.events import (
    ChainReaction,
    CrateCollected,
    Damage,
    EventBus,
    TurnStarted,
    WeaponFired,
    WormDied,
    WormDrowned,
)

if TYPE_CHECKING:
    from src.core.entities import Worm


@dataclass
class WeaponStats:
    uses: int = 0
    enemy_damage: int = 0
    self_damage: int = 0  # the shooter hurt itself
    team_damage: int = 0  # allies (not the shooter)
    kills: int = 0
    drowned: int = 0

    @property
    def damage_per_use(self) -> float:
        return self.enemy_damage / self.uses if self.uses else 0.0

    @property
    def self_damage_share(self) -> float:
        total = self.enemy_damage + self.self_damage + self.team_damage
        return (self.self_damage + self.team_damage) / total if total else 0.0


@dataclass
class TeamStats:
    damage_dealt: int = 0
    damage_taken: int = 0
    kills: int = 0
    deaths: int = 0
    crates: int = 0
    shots: int = 0
    drowned: int = 0  # own worms lost in the water
    friendly_fire: int = 0  # damage done to own worms (self included)


@dataclass
class TurnEntry:
    """One line of the turn summary."""

    worm_name: str
    team_index: int
    damage: int = 0
    died: str = ""  # "", "tot", "ertrunken"


@dataclass
class MatchStats:
    weapons: dict[str, WeaponStats] = field(default_factory=dict)
    teams: dict[int, TeamStats] = field(default_factory=dict)
    longest_chain: int = 0
    chains: int = 0
    turn: dict[int, TurnEntry] = field(default_factory=dict)  # by id(worm), current turn
    turn_chains: list[int] = field(default_factory=list)
    turn_crates: list[str] = field(default_factory=list)
    previous_turn: list[str] = field(default_factory=list)  # summary of the turn that ended
    team_weapons: dict[int, dict[str, int]] = field(default_factory=dict)  # uses per team
    best_turn: dict[int, int] = field(default_factory=dict)  # most enemy damage in one turn
    turn_damage: dict[int, int] = field(default_factory=dict)  # enemy damage this turn, by team
    own_kills: int = 0  # worms killed by their own team
    worm_damage: dict[tuple[int, str], int] = field(default_factory=dict)  # enemy damage by worm
    team_weapon_damage: dict[int, dict[str, int]] = field(default_factory=dict)

    def attach(self, bus: EventBus) -> "MatchStats":
        bus.subscribe(WeaponFired, self._fired)
        bus.subscribe(Damage, self._damage)
        bus.subscribe(WormDied, self._died)
        bus.subscribe(WormDrowned, self._drowned)
        bus.subscribe(ChainReaction, self._chain)
        bus.subscribe(CrateCollected, self._crate)
        bus.subscribe(TurnStarted, self._turn_started)
        return self

    def weapon(self, key: str) -> WeaponStats:
        return self.weapons.setdefault(key, WeaponStats())

    def team(self, index: int) -> TeamStats:
        return self.teams.setdefault(index, TeamStats())

    # ----------------------------------------------------------------- handlers
    def _fired(self, event: WeaponFired) -> None:
        self.weapon(event.weapon_key).uses += 1
        self.team(event.worm.team_index).shots += 1
        uses = self.team_weapons.setdefault(event.worm.team_index, {})
        uses[event.weapon_key] = uses.get(event.weapon_key, 0) + 1

    def _entry(self, worm: "Worm") -> TurnEntry:
        return self.turn.setdefault(id(worm), TurnEntry(worm.name, worm.team_index))

    def _damage(self, event: Damage) -> None:
        worm, attacker = event.worm, event.attacker
        self._entry(worm).damage += event.amount
        self.team(worm.team_index).damage_taken += event.amount
        if attacker is None or not event.source:
            return
        stats = self.weapon(event.source)
        if worm.team_index == attacker.team_index:
            self.team(attacker.team_index).friendly_fire += event.amount
        if worm is attacker:
            stats.self_damage += event.amount
        elif worm.team_index == attacker.team_index:
            stats.team_damage += event.amount
        else:
            key = (attacker.team_index, attacker.name)
            self.worm_damage[key] = self.worm_damage.get(key, 0) + event.amount
            by_weapon = self.team_weapon_damage.setdefault(attacker.team_index, {})
            by_weapon[event.source] = by_weapon.get(event.source, 0) + event.amount
            stats.enemy_damage += event.amount
            self.team(attacker.team_index).damage_dealt += event.amount
            team = attacker.team_index
            self.turn_damage[team] = self.turn_damage.get(team, 0) + event.amount
            self.best_turn[team] = max(self.best_turn.get(team, 0), self.turn_damage[team])

    def _killed(self, worm: "Worm", source: str, attacker: "Worm | None", how: str) -> None:
        self._entry(worm).died = how
        self.team(worm.team_index).deaths += 1
        if how == "ertrunken":
            self.team(worm.team_index).drowned += 1
        if attacker is not None and attacker.team_index == worm.team_index:
            self.own_kills += 1
        if attacker is not None and attacker.team_index != worm.team_index and source:
            stats = self.weapon(source)
            stats.kills += 1
            if how == "ertrunken":
                stats.drowned += 1
            self.team(attacker.team_index).kills += 1

    def _died(self, event: WormDied) -> None:
        self._killed(event.worm, event.source, event.attacker, "tot")

    def _drowned(self, event: WormDrowned) -> None:
        self._killed(event.worm, event.source, event.attacker, "ertrunken")

    def _chain(self, event: ChainReaction) -> None:
        self.chains += 1
        self.longest_chain = max(self.longest_chain, event.count)
        self.turn_chains.append(event.count)

    def _crate(self, event: CrateCollected) -> None:
        self.team(event.worm.team_index).crates += 1
        self.turn_crates.append(event.label)

    def _turn_started(self, event: TurnStarted) -> None:
        self.previous_turn = self.turn_summary()
        self.reset_turn()

    # ------------------------------------------------------------------ summary
    def reset_turn(self) -> None:
        self.turn = {}
        self.turn_damage = {}
        self.turn_chains = []
        self.turn_crates = []

    def turn_summary(self) -> list[str]:
        """German lines describing what happened in the current turn (empty if nothing)."""
        lines = []
        for entry in sorted(self.turn.values(), key=lambda e: (-e.damage, e.worm_name)):
            text = f"{entry.worm_name} -{entry.damage}" if entry.damage else entry.worm_name
            if entry.died:
                text += f" · {entry.died}"
            lines.append(text)
        lines += [f"{count}er-Kette!" for count in self.turn_chains]
        lines += self.turn_crates
        return lines

    # ------------------------------------------------------------------ results
    def best_weapon(self, team_index: int) -> str:
        """Key of the team's weapon with the most enemy damage (else the most used); ""."""
        damage = self.team_weapon_damage.get(team_index, {})
        if damage:
            return min(damage, key=lambda k: (-damage[k], k))
        uses = self.team_weapons.get(team_index, {})
        return min(uses, key=lambda k: (-uses[k], k)) if uses else ""

    def worm_of_the_match(self) -> tuple[int, str, int] | None:
        """(team index, worm name, enemy damage) of the worm that hurt the enemies most."""
        if not self.worm_damage:
            return None
        (team, name), damage = min(self.worm_damage.items(), key=lambda kv: (-kv[1], kv[0]))
        return (team, name, damage)
