"""Manager fit: how well a field manager suits a team AND its GM.

Score (0-100) = 60% fit with the team (window, market, roster, youth)
              + 40% alignment with the front office (data, patience, urgency).
"""
from __future__ import annotations

from .models import GM, Manager, ManagerFit, Team

TEAM_WEIGHT, GM_WEIGHT = 0.6, 0.4
INCUMBENT_BONUS = 3.0   # same continuity bonus GMs get with their own club


def _clip(x: float) -> float:
    return max(-1.0, min(1.0, x))


def _team_fit(m: Manager, t: Team):
    pros, cons, parts = [], [], []
    r, ps = m.ratings, t.playstyle

    # Competitive window
    if t.window == "contend":
        v = (r["experience"] + r["tactics"]) / 2
        parts.append((v - 6.5) / 3)
        if v >= 8:
            pros.append(f"Proven, tactically sharp (experience {r['experience']}, tactics "
                        f"{r['tactics']}) for a team that expects to win now.")
        elif r["experience"] <= 3:
            cons.append(f"Little managing experience ({r['experience']}/10) for a contender "
                        f"with October expectations.")
    else:
        v = (r["player_dev"] + r["clubhouse"]) / 2
        parts.append((v - 6.5) / 3)
        if r["player_dev"] >= 8:
            pros.append(f"Teacher's profile (player development {r['player_dev']}/10) suits "
                        f"a club in '{t.window}' mode.")
        elif r["player_dev"] <= 6:
            cons.append(f"Not known for developing young players ({r['player_dev']}/10), "
                        f"which a '{t.window}' club needs.")

    # Young talent on the way
    if t.farm >= 7:
        parts.append((r["player_dev"] - 6.5) / 3)
        if r["player_dev"] >= 8:
            pros.append(f"Can graduate a strong farm system ({t.farm}/10) into the majors.")

    # Market & spotlight
    if t.market == "large":
        parts.append((r["media"] - 6.5) / 3)
        if r["media"] >= 8:
            pros.append(f"Comfortable in a big-market spotlight (media {r['media']}/10).")
        elif r["media"] <= 5:
            cons.append(f"Untested in a big-market media spotlight ({r['media']}/10).")

    # Roster: bullpen, speed
    if ps["bullpen"] <= 5:
        parts.append((r["bullpen"] - 6.5) / 3)
        if r["bullpen"] >= 8:
            pros.append(f"Strong bullpen manager ({r['bullpen']}/10) can stretch a thin "
                        f"bullpen ({ps['bullpen']}/10).")
        elif r["bullpen"] <= 5:
            cons.append(f"Thin bullpen ({ps['bullpen']}/10) and a manager still learning "
                        f"bullpen usage ({r['bullpen']}/10).")
    elif ps["bullpen"] >= 8 and r["bullpen"] >= 9:
        pros.append("An elite bullpen in the hands of an elite bullpen manager.")
        parts.append(0.6)
    if ps["speed"] >= 8:
        parts.append((r["aggressiveness"] - 6) / 3)
        if r["aggressiveness"] >= 7:
            pros.append(f"Aggressive style unlocks a fast roster (speed {ps['speed']}/10).")
        elif r["aggressiveness"] <= 5:
            cons.append(f"Conservative style may waste a fast roster (speed {ps['speed']}/10).")

    # General in-game quality always matters
    parts.append((m.in_game - 6.5) / 2.5)
    score = _clip(sum(parts) / len(parts))
    return score, pros, cons


def _gm_fit(m: Manager, g: GM):
    pros, cons, parts = [], [], []
    r = m.ratings

    gap = g.r("analytics") - r["analytics"]
    parts.append(1 - abs(gap) / 2.5)
    if abs(gap) <= 1:
        pros.append(f"On the same page as {g.name} on data and strategy "
                    f"(GM analytics {g.r('analytics')}, manager {r['analytics']}).")
    elif gap >= 3:
        cons.append(f"{g.name} is far more data-driven ({g.r('analytics')}/10) than this "
                    f"manager ({r['analytics']}/10); friction over lineups and bullpen calls.")

    if g.r("patience") >= 8:
        parts.append((r["player_dev"] - 6.5) / 2.5)
        if r["player_dev"] >= 8:
            pros.append(f"Shares {g.name}'s patience with young players.")
        elif r["player_dev"] <= 6:
            cons.append(f"{g.name} builds through youth; this manager isn't known as a developer.")

    if g.r("win_now") >= 8:
        parts.append((r["experience"] - 5.5) / 3)
        if r["experience"] <= 3:
            cons.append(f"Rookie manager under a win-now executive ({g.name}): little margin "
                        f"for a slow start.")
        elif r["experience"] >= 8:
            pros.append(f"Veteran skipper who matches {g.name}'s win-now urgency.")

    if g.r("risk_tolerance") >= 8 and r["aggressiveness"] >= 7:
        pros.append("Bold front office, bold dugout: matching appetite for risk.")
        parts.append(0.4)

    return _clip(sum(parts) / len(parts)), pros, cons


def evaluate_manager(m: Manager, t: Team, g: GM) -> ManagerFit:
    ts, tp, tc = _team_fit(m, t)
    gs, gp, gc = _gm_fit(m, g)
    score = 50 + 50 * (TEAM_WEIGHT * ts + GM_WEIGHT * gs)
    fit = ManagerFit(manager=m, team=t, gm=g, score=max(0.0, min(100.0, score)),
                     team_score=ts, gm_score=gs, pros=tp + gp, cons=tc + gc)
    if m.runs(t.abbr):
        if m.status == "outgoing":
            fit.cons.append("Not returning in 2027: the club declined his option.")
        elif m.status == "incoming":
            fit.pros.append("Hand-picked by this front office this offseason.")
        else:
            fit.pros.append(f"Already knows the clubhouse (managing here since {m.since}).")
            fit.score = min(100.0, fit.score + INCUMBENT_BONUS)
    return fit


def rank_teams_for_manager(m: Manager, teams, gm_by_team) -> list[ManagerFit]:
    return sorted((evaluate_manager(m, t, gm_by_team[t.abbr]) for t in teams),
                  key=lambda f: f.score, reverse=True)


def rank_managers_for(t: Team, g: GM, managers) -> list[ManagerFit]:
    return sorted((evaluate_manager(m, t, g) for m in managers),
                  key=lambda f: f.score, reverse=True)
