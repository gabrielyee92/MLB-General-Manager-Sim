"""Game state: players, contracts, teams and the league.

Everything is plain dataclasses so a whole career can be saved to JSON.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

EVENTS = ("k", "bb", "hr", "b3", "b2", "b1")          # per-PA outcomes; out = remainder
POSITIONS = ("C", "1B", "2B", "3B", "SS", "LF", "CF", "RF", "DH")
LINEUP_SLOTS = POSITIONS
ACTIVE_ROSTER = 26
UNLIMITED_BUDGET = 100_000.0       # $M; effectively no limit
BUDGET_MODES = ("realistic", "custom", "unlimited")
MAX_PITCHERS = 13


@dataclass
class Contract:
    salary: float = 0.78          # $M per season
    years: int = 1                # seasons remaining, including the upcoming one
    kind: str = "pre-arb"         # pre-arb | arb | guaranteed | minor
    estimated: bool = True        # True when we estimated it (not a known deal)

    @property
    def total(self) -> float:
        return self.salary * self.years


@dataclass
class Player:
    id: int
    name: str
    age: int
    pos: str                       # primary position (P for pitchers, TWP for two-way)
    bats: str = "R"
    throws: str = "R"
    org: str = "FA"                # team abbreviation, or "FA"
    level: str = "MLB"             # MLB | AAA | AA | FA | DRAFT | RET
    bat: dict[str, float] | None = None    # true-talent batting rates per PA
    pit: dict[str, float] | None = None    # true-talent rates allowed per batter faced
    role: str = "H"                # H | SP | RP | TWP
    speed: int = 50
    defense: int = 50
    stamina: float = 4.5           # batters faced per appearance he can handle
    ovr: int = 40                  # 20-80 current overall
    pot: int = 40                  # 20-80 potential
    service: float = 0.0           # MLB service years (approx.)
    contract: Contract = field(default_factory=Contract)
    real: str = ""                 # short line describing his real recent stats
    stats: dict[str, dict] = field(default_factory=dict)   # "2027" -> {"bat":{}, "pit":{}}
    scout_error: int = 0           # draft prospects: hidden error in the shown potential
    fatigue: int = 0               # days of rest still needed (pitchers)
    days_since_pitched: int = 9

    @property
    def is_pitcher(self) -> bool:
        return self.pit is not None and self.role in ("SP", "RP", "TWP")

    @property
    def is_hitter(self) -> bool:
        return self.bat is not None and self.role in ("H", "TWP")

    def can_play(self, slot: str) -> bool:
        if not self.is_hitter:
            return False
        return slot == "DH" or slot in ELIGIBLE.get(self.pos, {self.pos})


# Which lineup slots each primary position can cover (DH is open to everyone)
ELIGIBLE: dict[str, set[str]] = {
    "C": {"C", "1B"},
    "1B": {"1B"},
    "2B": {"2B", "3B", "1B"},
    "3B": {"3B", "2B", "1B"},
    "SS": {"SS", "2B", "3B", "1B"},
    "LF": {"LF", "RF", "1B"},
    "RF": {"RF", "LF", "1B"},
    "CF": {"CF", "LF", "RF"},
    "OF": {"LF", "CF", "RF"},
    "IF": {"1B", "2B", "3B", "SS"},
    "DH": set(),
    "TWP": set(),
}


@dataclass
class TeamState:
    abbr: str
    name: str
    league: str
    division: str
    budget: float                  # payroll budget, $M
    gm: str                        # GM name (AI personality)
    manager: str
    lineup: list[tuple[str, int]] = field(default_factory=list)   # (slot, player id)
    rotation: list[int] = field(default_factory=list)
    bullpen: list[int] = field(default_factory=list)              # ordered: closer first
    rotation_idx: int = 0
    wins: int = 0
    losses: int = 0
    runs_for: int = 0
    runs_against: int = 0
    history: list[dict] = field(default_factory=list)
    auto_lineup: bool = True
    dead_money: list[dict] = field(default_factory=list)   # released players still being paid
    budget_mode: str = "realistic"  # realistic | custom | unlimited

    @property
    def unlimited(self) -> bool:
        return self.budget_mode == "unlimited"

    def budget_label(self) -> str:
        return "Unlimited" if self.unlimited else f"${self.budget:,.1f}M"


@dataclass
class League:
    year: int                      # the season being played / prepared for
    phase: str                     # offseason | season | playoffs
    user_team: str
    day: int = 0                   # day of the regular season (0 = not started)
    players: dict[int, Player] = field(default_factory=dict)
    teams: dict[str, TeamState] = field(default_factory=dict)
    schedule: list[list[tuple[str, str]]] = field(default_factory=list)   # per day (away, home)
    results: list[dict] = field(default_factory=list)                     # recent games
    news: list[str] = field(default_factory=list)
    fa_day: int = 0
    fa_offers: dict[int, list[dict]] = field(default_factory=dict)        # player id -> offers
    draft: dict[str, Any] = field(default_factory=dict)
    playoffs: dict[str, Any] = field(default_factory=dict)
    owner: dict[str, Any] = field(default_factory=dict)
    seed: int = 0
    next_id: int = 900_000_000     # ids for generated draft prospects

    # ------------------------------------------------------------------
    def roster(self, abbr: str, level: str | None = "MLB") -> list[Player]:
        return [p for p in self.players.values()
                if p.org == abbr and (level is None or p.level == level)]

    def payroll(self, abbr: str) -> float:
        live = sum(p.contract.salary for p in self.players.values()
                   if p.org == abbr and p.contract.kind != "minor")
        dead = sum(d["salary"] for d in self.teams[abbr].dead_money) if abbr in self.teams else 0
        return round(live + dead, 2)

    def log(self, msg: str) -> None:
        self.news.insert(0, f"[{self.stamp()}] {msg}")
        del self.news[400:]

    def stamp(self) -> str:
        if self.phase == "season":
            return f"{self.year} day {self.day}"
        if self.phase == "playoffs":
            return f"{self.year} postseason"
        return f"{self.year} offseason"

    # ---------------------------- save / load --------------------------
    def to_json(self) -> dict:
        d = asdict(self)
        d["players"] = {str(k): v for k, v in d["players"].items()}
        d["fa_offers"] = {str(k): v for k, v in d["fa_offers"].items()}
        return d

    @classmethod
    def from_json(cls, d: dict) -> "League":
        players = {}
        for k, v in d["players"].items():
            v = dict(v)
            v["contract"] = Contract(**v["contract"])
            players[int(k)] = Player(**v)
        teams = {}
        for k, v in d["teams"].items():
            v = dict(v)
            v["lineup"] = [tuple(x) for x in v["lineup"]]
            teams[k] = TeamState(**v)
        d = dict(d)
        d["players"], d["teams"] = players, teams
        d["schedule"] = [[tuple(g) for g in day] for day in d["schedule"]]
        d["fa_offers"] = {int(k): v for k, v in d["fa_offers"].items()}
        return cls(**d)
