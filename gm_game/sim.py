"""Plate-appearance-level game simulation.

Each PA combines the batter's and pitcher's true-talent rates against league
average using the odds-ratio method, then resolves baserunning. Starters pitch
until fatigue, then the bullpen takes over (closer for save situations).
"""
from __future__ import annotations

import random

from .models import EVENTS, League, Player, TeamState
from .ratings import LG


def _odds(b: float, p: float, lg: float) -> float:
    x = b * p / lg
    y = (1 - b) * (1 - p) / (1 - lg)
    return x / (x + y)


# League run environment: average rates of active MLB hitters / pitchers this season.
ENV: dict[str, float] = dict(LG)
SPREAD = 1.22          # widen talent gaps slightly (no injuries -> rosters are too even)


def set_environment(lg: League) -> None:
    hitters = [p.bat for p in lg.players.values() if p.level == "MLB" and p.is_hitter]
    pitchers = [p.pit for p in lg.players.values() if p.level == "MLB" and p.role in ("SP", "RP")]
    for e in EVENTS:
        hb = sum(h[e] for h in hitters) / max(1, len(hitters))
        pb = sum(q[e] for q in pitchers) / max(1, len(pitchers))
        ENV[e] = (hb + pb) / 2
    lg.owner["env"] = dict(ENV)


def _spread(x: float, e: str) -> float:
    return max(0.0005, ENV[e] + (x - ENV[e]) * SPREAD)


def matchup(bat: dict, pit: dict, def_factor: float) -> list[tuple[str, float]]:
    # odds-ratio vs. this league's environment, rescaled to real MLB averages
    probs = {e: _odds(_spread(bat[e], e), _spread(pit[e], e), ENV[e]) * LG[e] / ENV[e]
             for e in EVENTS}
    probs["b1"] *= def_factor
    probs["b2"] *= def_factor
    total = sum(probs.values())
    if total > 0.7:
        probs = {e: v * 0.7 / total for e, v in probs.items()}
    cum, acc = [], 0.0
    for e in EVENTS:
        acc += probs[e]
        cum.append((e, acc))
    return cum


def blank_bat() -> dict:
    return {"G": 0, "PA": 0, "AB": 0, "H": 0, "2B": 0, "3B": 0, "HR": 0, "R": 0, "RBI": 0,
            "BB": 0, "K": 0}


def blank_pit() -> dict:
    return {"G": 0, "GS": 0, "OUTS": 0, "BF": 0, "H": 0, "R": 0, "BB": 0, "K": 0, "HR": 0,
            "W": 0, "L": 0, "SV": 0}


def stat_line(p: Player, year: int, kind: str, bucket: str = "") -> dict:
    ys = p.stats.setdefault(f"{year}{bucket}", {})
    if kind not in ys:
        ys[kind] = blank_bat() if kind == "bat" else blank_pit()
    return ys[kind]


class _Side:
    def __init__(self, lg: League, team: TeamState, rng: random.Random):
        P = lg.players
        self.team = team
        self.lineup = [P[pid] for _, pid in team.lineup]
        fielders = [P[pid] for slot, pid in team.lineup if slot != "DH"]
        avg_def = sum(f.defense for f in fielders) / max(1, len(fielders))
        self.def_factor = 1 - (avg_def - 50) * 0.004      # good defense turns hits into outs
        rot = [P[pid] for pid in team.rotation if pid in P]
        rested = [p for p in rot if p.fatigue == 0]
        if rot:
            self.starter = rot[team.rotation_idx % len(rot)]
            if self.starter.fatigue > 0 and rested:
                self.starter = rested[0]
        else:
            self.starter = None
        self.bullpen = [P[pid] for pid in team.bullpen if pid in P]
        if self.starter is None and self.bullpen:
            self.starter = self.bullpen[-1]
        self.pitcher = self.starter
        self.used = [self.starter]
        self.bf = 0
        self.runs_vs_current = 0
        self.order = 0
        self.lead_when_entered: dict[int, int] = {}
        self.leash = self.starter.stamina * rng.uniform(0.85, 1.12)


def _pick_reliever(side: _Side, inning: int, lead: int) -> Player | None:
    avail = [p for p in side.bullpen if p not in side.used and p.fatigue == 0]
    if not avail:
        avail = [p for p in side.bullpen if p not in side.used]
    if not avail:
        return None
    closer = side.bullpen[0] if side.bullpen else None
    setup = side.bullpen[1:3]
    if inning >= 9 and 0 < lead <= 3 and closer in avail:
        return closer
    if inning >= 7 and 0 <= lead <= 3:
        for s in setup:
            if s in avail:
                return s
    others = [p for p in avail if p is not closer and p not in setup] or avail
    if lead < -3 or lead > 5:          # blowout: use the weakest arm
        return min(others, key=lambda p: p.ovr)
    return max(others, key=lambda p: p.ovr)


def play_game(lg: League, away: TeamState, home: TeamState, rng: random.Random,
              bucket: str = "") -> dict:
    """Simulate one game. `bucket` separates postseason stats (e.g. "post")."""
    year = lg.year
    if lg.owner.get("env") and ENV is not lg.owner["env"]:
        ENV.update(lg.owner["env"])
    sides = {"away": _Side(lg, away, rng), "home": _Side(lg, home, rng)}
    score = {"away": 0, "home": 0}
    hits = {"away": 0, "home": 0}
    rec = {"W": None, "L": None, "leader": None}

    def bat(p):  # noqa: ANN001
        return stat_line(p, year, "bat", bucket)

    def pit(p):  # noqa: ANN001
        return stat_line(p, year, "pit", bucket)

    for s in sides.values():
        for b in s.lineup:
            bat(b)["G"] += 1
        pit(s.starter)["G"] += 1
        pit(s.starter)["GS"] += 1

    def half_inning(inning: int, bat_key: str, pit_key: str, walkoff_possible: bool) -> None:
        off, dfn = sides[bat_key], sides[pit_key]
        outs = 0
        bases: list[Player | None] = [None, None, None]
        if inning >= 10:
            bases[1] = off.lineup[(off.order - 1) % 9]     # automatic runner
        while outs < 3:
            lead_def = score[pit_key] - score[bat_key]
            tired = dfn.bf >= dfn.leash
            shelled = dfn.pitcher is dfn.starter and dfn.runs_vs_current >= 6 and dfn.bf >= 12
            if tired or shelled:
                new = _pick_reliever(dfn, inning, lead_def)
                if new is not None:
                    dfn.pitcher, dfn.bf, dfn.runs_vs_current = new, 0, 0
                    dfn.used.append(new)
                    dfn.leash = new.stamina * rng.uniform(0.8, 1.25)
                    dfn.lead_when_entered[new.id] = lead_def
                    pit(new)["G"] += 1
                else:
                    dfn.leash += 6
            pitcher = dfn.pitcher
            batter = off.lineup[off.order % 9]
            off.order += 1
            bs, ps = bat(batter), pit(pitcher)
            bs["PA"] += 1
            ps["BF"] += 1
            dfn.bf += 1
            r = rng.random()
            ev = "out"
            for e, c in matchup(batter.bat or LG, pitcher.pit or LG, dfn.def_factor):
                if r < c:
                    ev = e
                    break
            scorers: list[Player] = []
            rbi = True
            if ev == "k":
                outs += 1
                bs["AB"] += 1
                bs["K"] += 1
                ps["K"] += 1
                ps["OUTS"] += 1
            elif ev == "bb":
                bs["BB"] += 1
                ps["BB"] += 1
                if bases[0]:
                    if bases[1]:
                        if bases[2]:
                            scorers.append(bases[2])
                        bases[2] = bases[1]
                    bases[1] = bases[0]
                bases[0] = batter
            elif ev == "out":
                bs["AB"] += 1
                ps["OUTS"] += 1
                outs += 1
                if outs < 3 and bases[0] and rng.random() < 0.11 * (1.3 - batter.speed / 100):
                    outs += 1                               # double play
                    ps["OUTS"] += 1
                    bases[0] = None
                    rbi = False
                if outs < 3 and bases[2] and rng.random() < 0.38:
                    scorers.append(bases[2])                # sac fly / productive out
                    bases[2] = None
                    bs["AB"] -= 1
                if outs < 3 and bases[1] and not bases[2] and rng.random() < 0.3:
                    bases[2], bases[1] = bases[1], None
            else:
                bs["AB"] += 1
                bs["H"] += 1
                ps["H"] += 1
                hits[bat_key] += 1
                if ev == "hr":
                    bs["HR"] += 1
                    ps["HR"] += 1
                    scorers += [b for b in bases if b] + [batter]
                    bases = [None, None, None]
                elif ev == "b3":
                    bs["3B"] += 1
                    scorers += [b for b in bases if b]
                    bases = [None, None, batter]
                elif ev == "b2":
                    bs["2B"] += 1
                    scorers += [b for b in bases[1:] if b]
                    if bases[0] and rng.random() < 0.40 + (bases[0].speed - 50) / 150:
                        scorers.append(bases[0])
                        bases = [None, batter, None]
                    else:
                        bases = [None, batter, bases[0]]
                else:  # single
                    new = [batter, None, None]
                    if bases[2]:
                        scorers.append(bases[2])
                    if bases[1]:
                        if rng.random() < 0.62 + (bases[1].speed - 50) / 150:
                            scorers.append(bases[1])
                        else:
                            new[2] = bases[1]
                    if bases[0]:
                        if new[2] is None and rng.random() < 0.28 + (bases[0].speed - 50) / 150:
                            new[2] = bases[0]
                        else:
                            new[1] = bases[0]
                    bases = new
            if scorers:
                n = len(scorers)
                for sc in scorers:
                    bat(sc)["R"] += 1
                if rbi:
                    bs["RBI"] += n
                ps["R"] += n
                dfn.runs_vs_current += n
                before = score[bat_key] - score[pit_key]
                score[bat_key] += n
                after = score[bat_key] - score[pit_key]
                if before <= 0 < after:                     # batting team takes the lead
                    rec["leader"], rec["W"], rec["L"] = bat_key, off.pitcher, pitcher
                if walkoff_possible and score["home"] > score["away"]:
                    return

    inning = 1
    while True:
        half_inning(inning, "away", "home", False)
        if inning >= 9 and score["home"] > score["away"]:
            break                                           # home team doesn't bat
        half_inning(inning, "home", "away", inning >= 9)
        if inning >= 9 and score["home"] != score["away"]:
            break
        inning += 1
        if inning > 25:                                     # safety valve
            score["home" if rng.random() < 0.5 else "away"] += 1
            break

    winner = "home" if score["home"] > score["away"] else "away"
    loser = "away" if winner == "home" else "home"
    ws, ls = sides[winner], sides[loser]
    wp, lp = rec["W"], rec["L"]
    if rec["leader"] != winner or wp is None:
        wp, lp = ws.used[-1], ls.pitcher
    if wp is ws.starter and pit(wp)["OUTS"] < 15 and len(ws.used) > 1:
        wp = ws.used[1]                                     # starters need 5 IP for the win
    sv = None
    fin = ws.used[-1]
    if fin is not wp and 0 < ws.lead_when_entered.get(fin.id, 0) <= 3:
        sv = fin
    pit(wp)["W"] += 1
    if lp is not None:
        pit(lp)["L"] += 1
    if sv is not None:
        pit(sv)["SV"] += 1

    for s in sides.values():
        for p in s.used:
            if p is s.starter:
                p.fatigue = 5
            else:
                p.fatigue = 2 if p.days_since_pitched == 0 else 0   # back-to-back -> rest
            p.days_since_pitched = -1
        s.team.rotation_idx += 1

    return {"day": lg.day, "away": away.abbr, "home": home.abbr,
            "away_runs": score["away"], "home_runs": score["home"],
            "away_hits": hits["away"], "home_hits": hits["home"], "innings": max(9, inning),
            "winner": ws.team.abbr, "W": wp.name, "L": lp.name if lp else "",
            "S": sv.name if sv else ""}


def end_of_day(lg: League) -> None:
    for p in lg.players.values():
        if p.pit is not None and p.level == "MLB":
            if p.fatigue > 0:
                p.fatigue -= 1
            p.days_since_pitched = min(9, p.days_since_pitched + 1)
