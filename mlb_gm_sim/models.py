"""Core data models for the MLB General Manager Simulation."""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# GM style attributes (all rated 1-10)
# --------------------------------------------------------------------------
GM_ATTRS: dict[str, str] = {
    "analytics": "Analytics / R&D usage",
    "scouting": "Scouting & talent evaluation",
    "player_dev": "Hitter / position-player development",
    "pitching_dev": "Pitching development",
    "trade_aggression": "Trade aggressiveness",
    "fa_spending": "Free-agent spending appetite",
    "patience": "Patience with prospects / rebuilds",
    "risk_tolerance": "Risk tolerance",
    "win_now": "Win-now urgency",
    "international": "International scouting & signings",
    "big_market": "Handling big-market pressure",
    "efficiency": "Payroll efficiency (wins per dollar)",
}

# Team playstyle attributes (all rated 1-10)
PLAYSTYLE_ATTRS: dict[str, str] = {
    "power": "Power hitting",
    "contact": "Contact / on-base",
    "speed": "Speed & baserunning",
    "defense": "Defense",
    "rotation": "Starting rotation",
    "bullpen": "Bullpen",
}

WINDOWS = ("contend", "bubble", "retool", "rebuild")


@dataclass
class GM:
    name: str
    title: str
    team: str                 # team they run (or last ran, if former)
    since: int                # year they took over that team
    background: str
    style: str                # one-paragraph description of how they run a team
    signature_moves: list[str]
    ratings: dict[str, int]
    status: str = "current"   # "current", "interim" or "former"
    status_note: str = ""     # e.g. how / when they left, or interim details

    def r(self, attr: str) -> int:
        return self.ratings[attr]

    @property
    def is_former(self) -> bool:
        return self.status == "former"

    def runs(self, abbr: str) -> bool:
        """True if this GM currently runs the given team."""
        return not self.is_former and self.team == abbr

    @property
    def archetype(self) -> str:
        """Short label summarizing the GM's dominant tendencies."""
        r = self.ratings
        if r["fa_spending"] >= 8 and r["win_now"] >= 9:
            return "Big-Market Closer"
        if r["efficiency"] >= 9 and r["analytics"] >= 9:
            return "Moneyball Innovator"
        if r["trade_aggression"] >= 9 and r["risk_tolerance"] >= 7:
            return "Gunslinger Dealmaker"
        if r["patience"] >= 8 and r["player_dev"] >= 8:
            return "Farm-System Architect"
        if r["patience"] >= 8:
            return "Patient Rebuilder"
        if r["pitching_dev"] >= 9:
            return "Pitching Lab Builder"
        if r["scouting"] >= 9:
            return "Scout-First Evaluator"
        if r["win_now"] >= 8:
            return "Win-Now Operator"
        return "Balanced Executive"


@dataclass
class Team:
    abbr: str
    name: str
    league: str               # "AL" / "NL"
    division: str             # "East" / "Central" / "West"
    market: str               # "small" / "mid" / "large"
    payroll_capacity: int     # 1-10: what the market/revenue can support
    owner_spend: int          # 1-10: how willing ownership is to actually spend
    roster: int               # 1-10: current MLB talent level
    farm: int                 # 1-10: farm system strength
    analytics_infra: int      # 1-10: existing R&D / tech infrastructure
    window: str               # one of WINDOWS
    playstyle: dict[str, int]
    needs: list[str]          # GM attribute keys this org most needs right now
    identity: str             # how the team plays / is built
    notes: str = ""

    @property
    def resources(self) -> float:
        return (self.payroll_capacity + self.owner_spend) / 2

    @property
    def full_division(self) -> str:
        return f"{self.league} {self.division}"


def letter_grade(s: float) -> str:
    for cutoff, g in ((88, "A+"), (82, "A"), (77, "A-"), (72, "B+"), (67, "B"),
                      (62, "B-"), (57, "C+"), (52, "C"), (47, "C-"), (40, "D")):
        if s >= cutoff:
            return g
    return "F"


@dataclass
class FitResult:
    gm: GM
    team: Team
    score: float
    components: dict[str, float] = field(default_factory=dict)
    pros: list[str] = field(default_factory=list)
    cons: list[str] = field(default_factory=list)

    @property
    def grade(self) -> str:
        return letter_grade(self.score)


# --------------------------------------------------------------------------
# Field managers (the person in the dugout)
# --------------------------------------------------------------------------
MANAGER_ATTRS: dict[str, str] = {
    "tactics": "In-game tactics",
    "bullpen": "Bullpen management",
    "analytics": "Embraces front-office data",
    "player_dev": "Developing young players",
    "clubhouse": "Clubhouse leadership & communication",
    "aggressiveness": "Aggressiveness (running game, bold calls)",
    "experience": "Managing experience & track record",
    "media": "Handling media / big-market spotlight",
}


@dataclass
class Manager:
    name: str
    team: str                 # team they manage (or last managed, if former)
    since: int                # year they took over that team
    background: str
    style: str
    highlights: list[str]
    ratings: dict[str, int]
    status: str = "current"   # "current", "incoming", "outgoing" or "former"
    status_note: str = ""

    def r(self, attr: str) -> int:
        return self.ratings[attr]

    @property
    def is_former(self) -> bool:
        return self.status == "former"

    def runs(self, abbr: str) -> bool:
        return not self.is_former and self.team == abbr

    @property
    def in_game(self) -> float:
        """Overall in-season managing quality (1-10)."""
        r = self.ratings
        return (r["tactics"] + r["bullpen"] + r["clubhouse"]) / 3

    @property
    def archetype(self) -> str:
        r = self.ratings
        if r["experience"] >= 9 and r["clubhouse"] >= 9:
            return "Proven Winner"
        if r["experience"] <= 2:
            return "First-Time Skipper"
        if r["tactics"] >= 9 and r["analytics"] >= 9:
            return "Analytical Tactician"
        if r["clubhouse"] >= 9:
            return "Players' Manager"
        if r["player_dev"] >= 8:
            return "Teacher / Developer"
        if r["aggressiveness"] >= 8:
            return "Aggressive Risk-Taker"
        return "Steady Hand"


@dataclass
class ManagerFit:
    manager: Manager
    team: Team
    gm: GM
    score: float
    team_score: float          # -1..1, manager vs. team needs
    gm_score: float            # -1..1, manager vs. GM philosophy
    pros: list[str] = field(default_factory=list)
    cons: list[str] = field(default_factory=list)

    @property
    def grade(self) -> str:
        return letter_grade(self.score)
