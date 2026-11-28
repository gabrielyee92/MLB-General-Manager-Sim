"""Multi-season franchise simulation driven by each GM's style.

Every offseason, each GM makes decisions that follow their ratings and their
team's constraints (budget, farm, window):

* BUY  - spend in free agency and trade prospects for big-league talent
* SELL - trade veterans for prospects and shed payroll
* HOLD - small moves, let the farm graduate

The field manager adds a small in-season edge (in-game skill plus fit with
the team and GM), helps prospects stick, and matters more in October.

Then a 162-game season is played, followed by the 12-team postseason
(3 division winners + 3 wild cards per league).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .fit import evaluate
from .manager_fit import evaluate_manager
from .managers import MANAGER_BY_TEAM
from .models import GM, Manager, Team

GAMES = 162


@dataclass
class Franchise:
    team: Team
    gm: GM
    manager: Manager
    talent: float
    farm: float
    infra: float
    payroll_load: float = 0.3        # 0-1 share of budget already committed
    window: str = "bubble"
    fit: float = 50.0
    mgr_fit: float = 50.0
    wins: int = 0
    log: list[str] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)

    @property
    def abbr(self) -> str:
        return self.team.abbr



@dataclass
class SeasonResult:
    year: int
    standings: dict[str, list[tuple[str, int]]]    # "AL East" -> [(abbr, wins)]
    playoff_teams: dict[str, list[str]]             # league -> seeds 1..6
    rounds: list[tuple[str, str, str, str]]         # (round, winner, loser, score)
    champion: str
    runner_up: str
    moves: dict[str, list[str]]


class League:
    def __init__(self, teams: list[Team], assignment: dict[str, GM],
                 seed: int | None = None, start_year: int = 2026,
                 managers: dict[str, Manager] | None = None):
        self.rng = random.Random(seed)
        self.year = start_year
        self.franchises: dict[str, Franchise] = {}
        managers = managers or MANAGER_BY_TEAM
        for t in teams:
            g, m = assignment[t.abbr], managers[t.abbr]
            self.franchises[t.abbr] = Franchise(
                team=t, gm=g, manager=m, mgr_fit=evaluate_manager(m, t, g).score, talent=5.5 + (t.roster - 5.5) * 0.85, farm=float(t.farm),
                infra=float(t.analytics_infra), window=t.window,
                payroll_load=0.25 + 0.06 * t.roster,
                fit=evaluate(g, t).score,
            )

    # ------------------------------------------------------------------
    # Offseason
    # ------------------------------------------------------------------
    def _offseason(self, f: Franchise, first: bool) -> list[str]:
        g, t, rng = f.gm, f.team, self.rng
        r = g.ratings
        moves: list[str] = []

        if not first:
            # Aging, attrition and regression (better rosters have more to lose)
            f.talent -= (0.4 + 0.16 * (f.talent - 5.5)) * rng.uniform(0.6, 1.4)
            # Contracts roll off
            f.payroll_load = max(0.0, f.payroll_load - 0.18)
            # Draft: worse records pick higher
            draft_boost = max(0.0, (81 - f.wins) / 81) * 1.2
            restock = 0.9 + (r["scouting"] + r["international"]) / 20 + draft_boost
            f.farm += restock * rng.uniform(0.7, 1.3)

        # Farm graduations
        # (a manager who develops young players helps them stick in the majors)
        grads = f.farm * 0.14 * (0.5 + r["player_dev"] / 10) * (0.85 + f.manager.r("player_dev") / 40)
        f.talent += grads
        f.farm -= f.farm * 0.16
        if grads > 0.9:
            moves.append(f"Graduated a wave of prospects (+{grads:.1f} talent).")

        # Pitching development and analytics edge
        f.talent += (r["pitching_dev"] - 5) * 0.05
        f.infra += (r["analytics"] - f.infra) * 0.25
        f.talent += (f.infra - 5) * 0.03

        # Decide the plan
        buy_line = 6.3 - (r["win_now"] - 5) * 0.3
        sell_line = 4.6 + (r["patience"] - 5) * 0.15
        budget = (t.resources / 10) * max(0.0, 1 - f.payroll_load)

        if f.talent >= buy_line or (f.window == "contend" and r["win_now"] >= 7):
            f.window = "contend"
            spend = budget * r["fa_spending"] / 10
            gain = spend * 1.7 * (0.75 + r["efficiency"] / 40)
            if gain > 0.15:
                f.talent += gain
                f.payroll_load += spend * 0.45
                moves.append(f"BUY: free-agent splash (+{gain:.1f} talent).")
            ammo = min(f.farm * 0.35, r["trade_aggression"] / 10 * 1.3)
            if ammo > 0.4:
                payoff = ammo * 0.6 * (0.8 + r["scouting"] / 25)
                payoff *= rng.uniform(1 - r["risk_tolerance"] / 25, 1 + r["risk_tolerance"] / 25)
                f.farm -= ammo
                f.talent += payoff
                moves.append(f"BUY: traded prospects for veterans (+{payoff:.1f} talent, "
                             f"-{ammo:.1f} farm).")
        elif f.talent <= sell_line:
            f.window = "rebuild"
            dump = f.talent * 0.09 * r["trade_aggression"] / 10
            f.talent -= dump
            haul = dump * 1.4 * (0.7 + r["scouting"] / 20)
            f.farm += haul
            f.payroll_load *= 0.7
            moves.append(f"SELL: traded veterans for prospects (+{haul:.1f} farm).")
        else:
            f.window = "bubble"
            spend = budget * r["fa_spending"] / 20
            gain = spend * 1.6 * (0.75 + r["efficiency"] / 40)
            f.talent += gain
            f.payroll_load += spend * 0.45
            moves.append(f"HOLD: targeted additions (+{gain:.1f} talent).")

        f.talent = max(0.5, min(11.0, f.talent))
        f.farm = max(0.0, min(10.0, f.farm))
        f.payroll_load = min(1.0, f.payroll_load)
        return moves

    # ------------------------------------------------------------------
    # Regular season and postseason
    # ------------------------------------------------------------------
    def strength(self, f: Franchise) -> float:
        """Win probability vs. a league-average team (talent is relative)."""
        return 0.5 + (f.talent - self._mean_talent) * 0.029 + self.manager_edge(f)

    @staticmethod
    def manager_edge(f: Franchise) -> float:
        """Dugout effect: in-game skill plus how well the manager fits team & GM.
        Roughly +/-2-3 wins over a season for the best/worst cases."""
        return (f.manager.in_game - 6.5) * 0.005 + (f.mgr_fit - 60) * 0.0002

    def _play_season(self):
        fr = list(self.franchises.values())
        self._mean_talent = sum(f.talent for f in fr) / len(fr)
        for f in fr:
            # Luck, injuries, and GM risk appetite
            noise = self.rng.gauss(0, 0.022 * (1 + f.gm.r("risk_tolerance") / 20))
            p = max(0.28, min(0.72, self.strength(f) + noise))
            f.wins = sum(self.rng.random() < p for _ in range(GAMES))

    def _game_prob(self, a: Franchise, b: Franchise) -> float:
        # October magnifies tactics and bullpen management
        def post(f):
            m = f.manager
            return self.strength(f) + ((m.r("tactics") + m.r("bullpen")) / 2 - 6.5) * 0.006
        pa, pb = post(a), post(b)
        return (pa * (1 - pb)) / (pa * (1 - pb) + pb * (1 - pa))   # log5

    def _series(self, a: Franchise, b: Franchise, games: int):
        need = games // 2 + 1
        wa = wb = 0
        p = self._game_prob(a, b)
        while wa < need and wb < need:
            if self.rng.random() < p:
                wa += 1
            else:
                wb += 1
        return (a, b, f"{wa}-{wb}") if wa > wb else (b, a, f"{wb}-{wa}")

    def _postseason(self, standings):
        rounds, pennant = [], {}
        seeds_by_league = {}
        for lg in ("AL", "NL"):
            fr = [f for f in self.franchises.values() if f.team.league == lg]
            leaders = []
            for div in ("East", "Central", "West"):
                d = sorted((f for f in fr if f.team.division == div),
                           key=lambda f: (f.wins, self.rng.random()), reverse=True)
                leaders.append(d[0])
            leaders.sort(key=lambda f: f.wins, reverse=True)
            rest = sorted((f for f in fr if f not in leaders),
                          key=lambda f: (f.wins, self.rng.random()), reverse=True)
            seeds = leaders + rest[:3]
            seeds_by_league[lg] = [s.abbr for s in seeds]
            s1, s2, s3, s4, s5, s6 = seeds
            w36, l, sc = self._series(s3, s6, 3); rounds.append((f"{lg} Wild Card", w36.abbr, l.abbr, sc))
            w45, l, sc = self._series(s4, s5, 3); rounds.append((f"{lg} Wild Card", w45.abbr, l.abbr, sc))
            d1, l, sc = self._series(s1, w45, 5); rounds.append((f"{lg} Division Series", d1.abbr, l.abbr, sc))
            d2, l, sc = self._series(s2, w36, 5); rounds.append((f"{lg} Division Series", d2.abbr, l.abbr, sc))
            champ, l, sc = self._series(d1, d2, 7); rounds.append((f"{lg} Championship Series", champ.abbr, l.abbr, sc))
            pennant[lg] = champ
        ws_w, ws_l, sc = self._series(pennant["AL"], pennant["NL"], 7)
        rounds.append(("World Series", ws_w.abbr, ws_l.abbr, sc))
        return seeds_by_league, rounds, ws_w.abbr, ws_l.abbr

    def play_year(self, first: bool = False) -> SeasonResult:
        moves = {abbr: self._offseason(f, first) for abbr, f in self.franchises.items()}
        # Talent is a zero-sum market: re-center the league so the average club
        # stays at 5.5, i.e. one team's gain is everyone else's relative loss.
        fr = list(self.franchises.values())
        shift = 5.5 - sum(f.talent for f in fr) / len(fr)
        for f in fr:
            f.talent = max(0.5, min(11.0, f.talent + shift))
        self._play_season()
        standings = {}
        for lg in ("AL", "NL"):
            for div in ("East", "Central", "West"):
                rows = [(f.abbr, f.wins) for f in self.franchises.values()
                        if f.team.league == lg and f.team.division == div]
                standings[f"{lg} {div}"] = sorted(rows, key=lambda x: x[1], reverse=True)
        seeds, rounds, champ, runner = self._postseason(standings)
        playoff = {a for s in seeds.values() for a in s}
        pennants = {w for (rnd, w, _l, _s) in rounds if "Championship Series" in rnd}
        for abbr, f in self.franchises.items():
            f.history.append({
                "year": self.year, "wins": f.wins, "talent": round(f.talent, 2),
                "farm": round(f.farm, 2), "playoffs": abbr in playoff,
                "pennant": abbr in pennants, "title": abbr == champ,
                "plan": moves[abbr][0].split(":")[0] if moves[abbr] else "-",
            })
        res = SeasonResult(self.year, standings, seeds, rounds, champ, runner, moves)
        self.year += 1
        return res

    def run(self, seasons: int) -> list[SeasonResult]:
        return [self.play_year(first=(i == 0)) for i in range(seasons)]

    # ------------------------------------------------------------------
    def gm_summary(self) -> list[dict]:
        rows = []
        for f in self.franchises.values():
            h = f.history
            rows.append({
                "gm": f.gm.name, "manager": f.manager.name, "team": f.abbr,
                "fit": round(f.fit, 1), "mgr_fit": round(f.mgr_fit, 1),
                "avg_wins": sum(x["wins"] for x in h) / len(h),
                "playoffs": sum(x["playoffs"] for x in h),
                "pennants": sum(x["pennant"] for x in h),
                "titles": sum(x["title"] for x in h),
                "end_talent": h[-1]["talent"], "end_farm": h[-1]["farm"],
            })
        return sorted(rows, key=lambda r: (r["titles"], r["pennants"], r["avg_wins"]),
                      reverse=True)


def monte_carlo(teams, assignment, seasons: int, runs: int, seed: int = 0,
                managers: dict[str, Manager] | None = None) -> dict[str, dict]:
    """Average outcomes per team over many simulated multi-season runs."""
    agg: dict[str, dict] = {t.abbr: {"wins": 0.0, "playoffs": 0, "pennants": 0, "titles": 0}
                            for t in teams}
    for i in range(runs):
        lg = League(teams, assignment, seed=seed + i, managers=managers)
        lg.run(seasons)
        for abbr, f in lg.franchises.items():
            a = agg[abbr]
            a["wins"] += sum(x["wins"] for x in f.history) / seasons
            a["playoffs"] += sum(x["playoffs"] for x in f.history)
            a["pennants"] += sum(x["pennant"] for x in f.history)
            a["titles"] += sum(x["title"] for x in f.history)
    for a in agg.values():
        a["wins"] /= runs
        a["playoff_rate"] = a.pop("playoffs") / (runs * seasons)
        a["pennant_rate"] = a.pop("pennants") / (runs * seasons)
        a["title_rate"] = a.pop("titles") / (runs * seasons)
    return agg
