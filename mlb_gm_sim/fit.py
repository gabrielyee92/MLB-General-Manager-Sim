"""GM-to-team fit engine.

A fit score (0-100) is a weighted blend of seven components, each scored from
-1 (bad match) to +1 (great match). Every component also writes human-readable
pros and cons so you can see *why* a GM fits or doesn't.
"""
from __future__ import annotations

from .models import GM, GM_ATTRS, PLAYSTYLE_ATTRS, FitResult, Team

WEIGHTS: dict[str, float] = {
    "window": 0.22,       # win-now urgency vs. the team's competitive window
    "resources": 0.20,    # spending style vs. payroll + ownership
    "needs": 0.20,        # GM strengths vs. the org's biggest needs
    "farm": 0.12,         # how the GM would use the farm system
    "analytics": 0.10,    # GM analytics vs. existing R&D infrastructure
    "playstyle": 0.08,    # can the GM fix the roster's weakest areas?
    "market": 0.08,       # market size / media pressure
}

WINDOW_TARGET = {"contend": 9.0, "bubble": 6.5, "retool": 4.5, "rebuild": 2.5}
INCUMBENT_BONUS = 3.0


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _label(attr: str) -> str:
    return GM_ATTRS.get(attr, PLAYSTYLE_ATTRS.get(attr, attr)).lower()


# ---------------------------------------------------------------------------
# Components: each returns (score, pros, cons)
# ---------------------------------------------------------------------------
def _window(g: GM, t: Team):
    pros, cons = [], []
    target = WINDOW_TARGET[t.window]
    wn = g.r("win_now")
    diff = wn - target
    score = _clip(1 - abs(diff) / 3.5)

    if abs(diff) <= 1.5:
        pros.append(f"Win-now urgency ({wn}/10) matches a club in '{t.window}' mode.")
    elif diff > 0:
        cons.append(f"Win-now instincts ({wn}/10) could push premature all-in moves "
                    f"on a club that should be in '{t.window}' mode.")
        if t.window in ("rebuild", "retool") and g.r("risk_tolerance") >= 8:
            cons.append("High-risk dealmaking could short-circuit the rebuild by "
                        "trading away the next core.")
            score -= 0.2
    else:
        cons.append(f"Patient approach (win-now {wn}/10) may frustrate an owner and "
                    f"fan base expecting a title now.")

    if t.window in ("rebuild", "retool"):
        builder = (g.r("patience") + g.r("player_dev") + g.r("scouting")) / 3
        if builder >= 8:
            pros.append(f"Proven rebuild toolkit: patience {g.r('patience')}, "
                        f"development {g.r('player_dev')}, scouting {g.r('scouting')}.")
            score += 0.2
        elif builder <= 5.5:
            cons.append("Lacks the scouting/development profile a rebuild requires.")
            score -= 0.2
    return _clip(score), pros, cons


def _resources(g: GM, t: Team):
    pros, cons = [], []
    res = t.resources
    fa = g.r("fa_spending")
    eff = g.r("efficiency")
    score = 1 - abs(fa - res) / 4.5

    if fa >= 7 and res >= 7:
        pros.append(f"Free-agent appetite ({fa}/10) is backed by a deep-pocketed "
                    f"club (resources {res:.1f}/10).")
    elif fa >= 7 and res <= 4.5:
        cons.append(f"Likes to spend in free agency ({fa}/10), but ownership and "
                    f"market can't fund it (resources {res:.1f}/10).")
    elif fa <= 4 and res >= 8:
        cons.append(f"Frugal habits ({fa}/10) may leave a big payroll budget "
                    f"under-used (resources {res:.1f}/10).")

    if res <= 4.5:
        score += (eff - 6) / 6
        if eff >= 8:
            pros.append(f"Elite payroll efficiency ({eff}/10) thrives on a shoestring budget.")
        elif eff <= 5:
            cons.append(f"Low payroll efficiency ({eff}/10) is dangerous with this little money.")
    elif res >= 8 and eff >= 8:
        pros.append("Efficiency plus resources: can build a superteam without "
                    "wasting money on dead contracts.")
        score += 0.15
    if t.owner_spend <= 3 and g.r("big_market") >= 8 and fa >= 8:
        cons.append("Accustomed to big budgets; likely to clash with a cost-cutting owner.")
    return _clip(score), pros, cons


def _needs(g: GM, t: Team):
    pros, cons = [], []
    vals = [g.r(n) for n in t.needs]
    avg = sum(vals) / len(vals)
    score = (avg - 6) / 3
    for n in t.needs:
        v = g.r(n)
        if v >= 8:
            pros.append(f"Addresses a key need: {_label(n)} ({v}/10).")
        elif v <= 5:
            cons.append(f"Weak where the club needs help: {_label(n)} ({v}/10).")
    return _clip(score), pros, cons


def _farm(g: GM, t: Team):
    pros, cons = [], []
    farm = t.farm
    ta, pat = g.r("trade_aggression"), g.r("patience")
    score = 0.0
    if t.window in ("contend", "bubble"):
        if farm >= 6:
            if ta >= 7:
                pros.append(f"Strong farm ({farm}/10) gives this aggressive trader "
                            f"({ta}/10) ammunition for deadline upgrades.")
                score += 0.6
            elif pat >= 8:
                cons.append("May sit on prospect capital when the window calls for "
                            "consolidation trades.")
                score -= 0.2
            else:
                score += 0.3
        elif farm <= 3:
            restock = (g.r("scouting") + g.r("international")) / 2
            if ta >= 9 and g.r("patience") <= 3:
                cons.append(f"Thin farm ({farm}/10) can't support this GM's habit of "
                            f"trading prospects for stars.")
                score -= 0.6
            if restock >= 8:
                pros.append(f"Scouting/international strength ({restock:.1f}/10) can "
                            f"refill a thin farm.")
                score += 0.5
            elif restock <= 6:
                cons.append(f"Thin farm ({farm}/10) and limited restocking skill.")
                score -= 0.3
    else:  # retool / rebuild
        grow = (pat + g.r("player_dev")) / 2
        score += (grow - 6) / 3
        if farm >= 6 and grow >= 8:
            pros.append(f"Would develop a promising farm ({farm}/10) instead of "
                        f"trading it away.")
        if farm <= 4 and g.r("scouting") >= 8:
            pros.append("Scouting chops to rebuild a bare farm through the draft.")
            score += 0.3
        if ta >= 9 and pat <= 3:
            cons.append("Tendency to flip prospects for veterans is a poor match "
                        "for a rebuilding club.")
            score -= 0.4
    return _clip(score), pros, cons


def _analytics(g: GM, t: Team):
    pros, cons = [], []
    a, infra = g.r("analytics"), t.analytics_infra
    if infra <= 4:
        score = (a - 6) / 3
        if a >= 8:
            pros.append(f"Would modernize a lagging R&D department (infra {infra}/10).")
            cons.append("Building analytics infrastructure from scratch takes 2-3 years.")
        elif a <= 6:
            cons.append(f"Traditional approach ({a}/10) leaves an already thin "
                        f"analytics operation (infra {infra}/10) behind the league.")
    elif infra >= 8:
        score = (a - 7) / 2.5
        if a >= 9:
            pros.append(f"Can fully leverage an elite R&D department (infra {infra}/10).")
        elif a <= 6:
            cons.append(f"May under-use the club's advanced analytics department "
                        f"(infra {infra}/10); culture clash risk.")
    else:
        score = (a - 6.5) / 3.5
    return _clip(score), pros, cons


def _playstyle(g: GM, t: Team):
    pros, cons = [], []
    ps = t.playstyle
    score = 0.0
    pitching = min(ps["rotation"], ps["bullpen"])
    hitting = min(ps["power"], ps["contact"])
    if pitching <= 4:
        pd = g.r("pitching_dev")
        score += (pd - 6) / 3
        weak = "rotation" if ps["rotation"] <= ps["bullpen"] else "bullpen"
        if pd >= 8:
            pros.append(f"Pitching-development expertise ({pd}/10) can fix a weak "
                        f"{weak} ({ps[weak]}/10).")
        elif pd <= 5:
            cons.append(f"Weak {weak} ({ps[weak]}/10) and no pitching-development "
                        f"track record ({pd}/10).")
    if hitting <= 4:
        hd = (g.r("player_dev") + g.r("scouting")) / 2
        score += (hd - 6) / 3
        weak = "power" if ps["power"] <= ps["contact"] else "contact"
        if hd >= 8:
            pros.append(f"Hitting development/scouting ({hd:.1f}/10) can address a "
                        f"lineup lacking {weak} ({ps[weak]}/10).")
        elif hd <= 6:
            cons.append(f"Lineup lacks {weak} ({ps[weak]}/10) and the GM isn't known "
                        f"for developing bats.")
    if ps["defense"] <= 4 and g.r("analytics") >= 8:
        pros.append("Analytics-driven positioning and run-prevention can patch "
                    f"poor defense ({ps['defense']}/10).")
        score += 0.3
    # Style synergy: run-prevention orgs with pitching-lab GMs
    if ps["rotation"] + ps["bullpen"] >= 15 and g.r("pitching_dev") >= 9:
        pros.append("Philosophy match: a pitching-first organization with a "
                    "pitching-lab GM.")
        score += 0.3
    if ps["speed"] + ps["defense"] >= 15 and g.r("analytics") >= 9 and g.r("efficiency") >= 9:
        pros.append("Philosophy match: speed-and-defense run prevention suits a "
                    "Moneyball-style executive.")
        score += 0.2
    return _clip(score), pros, cons


def _market(g: GM, t: Team):
    pros, cons = [], []
    bm = g.r("big_market")
    if t.market == "large":
        score = (bm - 6.5) / 3
        if bm >= 8:
            pros.append(f"Comfortable under big-market media pressure ({bm}/10).")
        elif bm <= 5:
            cons.append(f"Untested in a pressure-cooker market ({bm}/10).")
    elif t.market == "small":
        score = (g.r("efficiency") - 6.5) / 3
        if bm >= 9 and g.r("fa_spending") >= 8:
            cons.append("Big-market operator would be boxed in by a small market's revenue.")
            score -= 0.3
    else:
        score = 0.2
    return _clip(score), pros, cons


COMPONENTS = {
    "window": _window,
    "resources": _resources,
    "needs": _needs,
    "farm": _farm,
    "analytics": _analytics,
    "playstyle": _playstyle,
    "market": _market,
}


def evaluate(g: GM, t: Team, incumbent_bonus: bool = True) -> FitResult:
    res = FitResult(gm=g, team=t, score=0.0)
    total = 0.0
    for key, fn in COMPONENTS.items():
        s, pros, cons = fn(g, t)
        res.components[key] = s
        res.pros.extend(pros)
        res.cons.extend(cons)
        total += WEIGHTS[key] * s
    score = 50 + 50 * total
    if incumbent_bonus and g.team == t.abbr:
        score += INCUMBENT_BONUS
        res.pros.append(f"Institutional knowledge: has run the club since {g.since}.")
    res.score = max(0.0, min(100.0, score))
    return res


def fit_matrix(gms, teams, incumbent_bonus: bool = True) -> dict[tuple[str, str], FitResult]:
    return {(g.name, t.abbr): evaluate(g, t, incumbent_bonus) for g in gms for t in teams}


def rank_teams_for(g: GM, teams) -> list[FitResult]:
    return sorted((evaluate(g, t) for t in teams), key=lambda r: r.score, reverse=True)


def rank_gms_for(t: Team, gms) -> list[FitResult]:
    return sorted((evaluate(g, t) for g in gms), key=lambda r: r.score, reverse=True)


# ---------------------------------------------------------------------------
# Optimal league-wide assignment (Hungarian algorithm, maximizes total fit)
# ---------------------------------------------------------------------------
def _hungarian(cost: list[list[float]]) -> list[int]:
    """Min-cost assignment for a square matrix. Returns col index for each row."""
    n = len(cost)
    INF = float("inf")
    u, v = [0.0] * (n + 1), [0.0] * (n + 1)
    p, way = [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [INF] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], INF, 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    assign = [0] * n
    for j in range(1, n + 1):
        assign[p[j] - 1] = j - 1
    return assign


def optimal_assignment(gms, teams, incumbent_bonus: bool = False) -> dict[str, str]:
    """Return {team_abbr: gm_name} maximizing total league fit."""
    matrix = [[-evaluate(g, t, incumbent_bonus).score for t in teams] for g in gms]
    cols = _hungarian(matrix)
    return {teams[c].abbr: gms[i].name for i, c in enumerate(cols)}
