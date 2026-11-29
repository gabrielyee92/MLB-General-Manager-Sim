"""Turn real stats into true-talent rates, 20-80 ratings, value and contracts.

Rates are per plate appearance (hitters) or per batter faced (pitchers):
k, bb (walks + HBP), hr, b3, b2, b1; everything else is an out in play.
"""
from __future__ import annotations

import math
import random

from .models import EVENTS, Contract, Player

# League-average rates (recent MLB environment)
LG = {"k": 0.222, "bb": 0.094, "hr": 0.030, "b3": 0.004, "b2": 0.043, "b1": 0.142}
# Linear-weight run values (wOBA scale)
WOBA_W = {"bb": 0.69, "b1": 0.88, "b2": 1.25, "b3": 1.58, "hr": 2.03}
LG_WOBA = sum(LG[e] * w for e, w in WOBA_W.items())
WOBA_SCALE = 1.2
RUNS_PER_WIN = 10.0
DOLLARS_PER_WAR = 9.0          # $M per WAR on the free-agent market
MIN_SALARY = 0.78

# Regression: PA/BF of league-average performance added to each player's sample
REG_BAT = {"k": 70, "bb": 130, "hr": 180, "b3": 600, "b2": 500, "b1": 700}
REG_PIT = {"k": 80, "bb": 180, "hr": 900, "b3": 2500, "b2": 1600, "b1": 1600}
YEAR_W = {2026: 5, 2025: 4, 2024: 3}
# Minor-league translations (multiply the MiLB rate to get an MLB-equivalent)
MILB = {
    11: {"k": 1.15, "bb": 0.88, "hr": 0.75, "b3": 0.85, "b2": 0.86, "b1": 0.90, "w": 0.45},
    12: {"k": 1.30, "bb": 0.82, "hr": 0.62, "b3": 0.80, "b2": 0.80, "b1": 0.85, "w": 0.25},
}
# Typical glove at each position on the 20-80 defense scale (defense is absolute;
# WAR credits only the part above or below a normal fielder at that position).
DEF_BASE = {"C": 6, "SS": 9, "CF": 8, "2B": 4, "3B": 4, "1B": -6, "DH": -14, "LF": -1,
            "RF": 1, "TWP": -10, "OF": 2, "IF": 3}
POS_ADJ = {"C": 12.5, "SS": 7.5, "2B": 2.5, "3B": 2.5, "CF": 2.5, "LF": -7.5, "RF": -7.5,
           "1B": -12.5, "DH": -17.5, "OF": -2.5, "IF": 0.0, "TWP": -17.5}


def _rng(pid: int, salt: str) -> random.Random:
    return random.Random(f"{pid}-{salt}")


# ---------------------------------------------------------------------------
# Rates from stat lines
# ---------------------------------------------------------------------------
def _counts(stat: dict, pitching: bool) -> dict[str, float] | None:
    n = stat.get("battersFaced") if pitching else stat.get("plateAppearances")
    if not n:
        return None
    hits = stat.get("hits", 0) or 0
    d, t, hr = stat.get("doubles", 0) or 0, stat.get("triples", 0) or 0, stat.get("homeRuns", 0) or 0
    return {"n": float(n), "k": stat.get("strikeOuts", 0) or 0,
            "bb": (stat.get("baseOnBalls", 0) or 0) + (stat.get("hitByPitch", 0) or 0)
                  + (stat.get("intentionalWalks", 0) or 0) * 0,
            "hr": hr, "b3": t, "b2": d, "b1": max(0, hits - d - t - hr)}


def rates_from_lines(lines: list[dict], pitching: bool) -> tuple[dict[str, float], float]:
    """Weighted, translated, regressed rates. Returns (rates, effective sample)."""
    tot = {e: 0.0 for e in EVENTS}
    n_tot = 0.0
    for ln in lines:
        c = _counts(ln["stat"], pitching)
        if not c:
            continue
        w = YEAR_W.get(ln["year"], 2)
        tr = MILB.get(ln["sport"])
        if tr:
            w *= tr["w"]
        for e in EVENTS:
            rate = c[e] / c["n"]
            if tr:
                # pitchers: translation works the other way (fewer K, more damage in MLB)
                f = tr[e] if not pitching else (1 / tr[e] if e == "k" else 2 - tr[e])
                rate *= f
            tot[e] += rate * c["n"] * w
        n_tot += c["n"] * w
    reg = REG_PIT if pitching else REG_BAT
    scale = sum(YEAR_W.values()) / 3            # keep regression comparable to 1 season
    # Regress toward a prior that depends on where the playing time came from:
    # big leaguers toward slightly-below MLB average, minor leaguers well below it.
    mlb_n = sum((_counts(ln["stat"], pitching) or {"n": 0})["n"] * YEAR_W.get(ln["year"], 2)
                for ln in lines if ln["sport"] == 1)
    mlb_frac = mlb_n / n_tot if n_tot else 0.0
    prior = shift_quality(LG, -0.3 * mlb_frac - 3.2 * (1 - mlb_frac), pitching)
    rates = {}
    for e in EVENTS:
        r = reg[e] * scale
        rates[e] = (tot[e] + prior[e] * r) / (n_tot + r) if (n_tot + r) else prior[e]
    return rates, n_tot / scale


def woba(r: dict[str, float]) -> float:
    return sum(r[e] * w for e, w in WOBA_W.items())


def age_adjust(r: dict[str, float], age: int, pitching: bool, amount: float = 1.0) -> dict:
    """Project one year forward along a typical aging curve."""
    if age <= 24:
        q = 0.6
    elif age <= 27:
        q = 0.3
    elif age <= 30:
        q = 0.0
    elif age <= 33:
        q = -0.35
    else:
        q = -0.7
    return shift_quality(r, q * amount, pitching)


def shift_quality(r: dict[str, float], q: float, pitching: bool) -> dict[str, float]:
    """Make a rate profile better (q>0) or worse (q<0). For pitchers 'better'
    means fewer hits/walks allowed and more strikeouts."""
    s = q if not pitching else -q
    out = dict(r)
    out["k"] = r["k"] * math.exp(-0.06 * s)
    out["bb"] = r["bb"] * math.exp(0.05 * s)
    out["hr"] = r["hr"] * math.exp(0.09 * s)
    out["b2"] = r["b2"] * math.exp(0.05 * s)
    out["b3"] = r["b3"] * math.exp(0.04 * s)
    out["b1"] = r["b1"] * math.exp(0.025 * s)
    return out


# ---------------------------------------------------------------------------
# Value: WAR-style projections and 20-80 overall
# ---------------------------------------------------------------------------
def bat_war(p: Player, pa: float = 600, pos_weight: float = 1.0) -> float:
    runs = (woba(p.bat) - LG_WOBA) / WOBA_SCALE * pa
    runs += POS_ADJ.get(p.pos, 0) * pa / 600 * pos_weight
    runs += (p.defense - 50 - DEF_BASE.get(p.pos, 0)) * 0.4 * pa / 600   # fielding vs. peers
    runs += (p.speed - 50) * 0.08 * pa / 600         # baserunning
    runs += 20 * pa / 600                            # replacement level
    return runs / RUNS_PER_WIN


def pit_war(p: Player, bf: float | None = None) -> float:
    if bf is None:
        bf = 800 if p.role in ("SP", "TWP") else 270
    runs = (LG_WOBA - woba(p.pit)) / WOBA_SCALE * bf
    runs += (0.03 if p.role in ("SP", "TWP") else 0.02) * bf
    return runs / RUNS_PER_WIN


def proj_war(p: Player) -> float:
    w = 0.0
    if p.bat is not None and p.role in ("H", "TWP"):
        w += bat_war(p)
    if p.pit is not None and p.role in ("SP", "RP", "TWP"):
        w += pit_war(p)
    return w


def war_to_ovr(war: float, role: str) -> int:
    bump = 0
    if role == "RP":
        war = war * 3.0                    # scale a reliever season to a starter's
    elif role == "SP":
        bump = 4                           # keep aces on the same scale as star hitters
    return int(max(20, min(80, round(47 + bump + (war - 1.5) * 5.5))))


def overall(p: Player) -> int:
    """20-80 overall. Value calculations use full WAR; the displayed OVR counts the
    positional adjustment at half weight so elite DH/1B bats still read as stars."""
    if p.role == "TWP":
        return war_to_ovr((bat_war(p, pos_weight=0.5) + pit_war(p)) * 0.8, "H")
    if p.role == "H":
        return war_to_ovr(bat_war(p, pos_weight=0.5), "H")
    return war_to_ovr(proj_war(p), p.role)


def component_ratings(p: Player) -> dict[str, int]:
    """Scouting-style 20-80 tools for display."""
    def scale(val, lg, sd, invert=False):
        z = (val - lg) / sd
        return int(max(20, min(80, round(50 + (-z if invert else z) * 10))))
    out = {}
    if p.bat:
        b = p.bat
        avg_like = (b["b1"] + b["b2"] + b["b3"] + b["hr"]) / max(0.01, 1 - b["bb"])
        out["Contact"] = scale(avg_like - b["k"] * 0.35, 0.245 - 0.222 * 0.35, 0.03)
        out["Power"] = scale(b["hr"] + 0.3 * b["b2"], 0.030 + 0.3 * 0.043, 0.012)
        out["Eye"] = scale(b["bb"], LG["bb"], 0.025)
        out["Speed"] = p.speed
        out["Defense"] = p.defense
    if p.pit:
        q = p.pit
        out["Stuff"] = scale(q["k"], LG["k"], 0.045)
        out["Control"] = scale(q["bb"], LG["bb"], 0.022, invert=True)
        out["Movement"] = scale(q["hr"] + 0.25 * (q["b1"] + q["b2"]), 0.030 + 0.25 * 0.185, 0.012,
                                invert=True)
        out["Stamina"] = int(max(20, min(80, round(20 + p.stamina * 2.2))))
    return out


def estimate_potential(p: Player) -> int:
    rng = _rng(p.id, "pot")
    if p.age >= 29:
        return p.ovr
    years = max(0, 27 - p.age)
    growth = years * rng.uniform(1.2, 3.0)
    if p.level in ("AA",):
        growth += 2
    return int(min(80, max(p.ovr, round(p.ovr + growth))))


# ---------------------------------------------------------------------------
# Contracts (estimated; MLB's API has no salary data)
# ---------------------------------------------------------------------------
# Well-known guaranteed deals: (AAV $M, final season)
KNOWN_DEALS = {
    "Shohei Ohtani": (70.0, 2033), "Juan Soto": (51.0, 2039), "Aaron Judge": (40.0, 2031),
    "Vladimir Guerrero Jr.": (35.7, 2039), "Gerrit Cole": (36.0, 2028),
    "Mookie Betts": (30.4, 2032), "Freddie Freeman": (27.0, 2027),
    "Bryce Harper": (25.4, 2031), "Trea Turner": (27.3, 2033), "Manny Machado": (35.0, 2033),
    "Fernando Tatis Jr.": (24.3, 2034), "Corey Seager": (32.5, 2031),
    "Yoshinobu Yamamoto": (27.0, 2035), "Max Fried": (27.3, 2032),
    "Rafael Devers": (31.4, 2033), "Bobby Witt Jr.": (26.2, 2034),
    "Corbin Burnes": (35.0, 2030), "Xander Bogaerts": (25.5, 2033),
    "Julio Rodríguez": (17.5, 2034), "Ronald Acuña Jr.": (17.0, 2028),
    "Austin Riley": (21.2, 2032), "Matt Olson": (21.0, 2029), "José Ramírez": (25.0, 2032),
    "Willy Adames": (26.0, 2031), "Cal Raleigh": (17.5, 2030), "Corbin Carroll": (18.6, 2031),
    "Spencer Strider": (15.0, 2029), "Michael Harris II": (8.3, 2030), "Logan Webb": (18.0, 2028),
    "Jackson Chourio": (10.3, 2032), "Jackson Merrill": (11.9, 2034), "Blake Snell": (36.4, 2029), "Zack Wheeler": (42.0, 2027),
    "Aaron Nola": (24.6, 2030), "Francisco Lindor": (34.1, 2031), "Carlos Correa": (33.3, 2028),
    
}


def service_years(p_debut: str | None, season: int) -> float:
    if not p_debut:
        return 0.0
    y = int(p_debut[:4])
    return max(0.0, season - y - 0.4)


def market_value(p: Player, years: int | None = None) -> tuple[float, int]:
    """(AAV $M, years) a free agent could expect."""
    war = max(0.0, proj_war(p))
    if years is None:
        years = 1 if p.age >= 34 else 2 if p.age >= 32 else 4 if p.age >= 29 else 6
        if war < 1.5:
            years = min(years, 1 if war < 0.8 else 2)
    # average projected WAR over the deal with aging
    avg = sum(max(0.0, war - max(0, p.age + i - 30) * 0.45) for i in range(years)) / years
    aav = max(MIN_SALARY, round(avg * DOLLARS_PER_WAR * 0.92, 1))
    return aav, years


def estimate_contract(p: Player, season: int) -> Contract:
    if p.name in KNOWN_DEALS:
        aav, last = KNOWN_DEALS[p.name]
        return Contract(salary=aav, years=max(1, last - season), kind="guaranteed", estimated=False)
    if p.level in ("AAA", "AA") and p.service < 0.5:
        return Contract(salary=0.05, years=3, kind="minor")
    rng = _rng(p.id, "contract")
    svc = p.service
    if svc < 3:
        return Contract(salary=MIN_SALARY + (0.1 if svc >= 1 else 0),
                        years=max(1, round(6 - svc)), kind="pre-arb")
    war = max(0.0, proj_war(p))
    if svc < 6:
        frac = 0.16 + (svc - 3) * 0.09
        sal = max(MIN_SALARY, round(war * DOLLARS_PER_WAR * frac + 1.0, 1))
        return Contract(salary=sal, years=max(1, round(6 - svc)), kind="arb")
    aav, yrs = market_value(p)
    left = max(1, min(yrs, rng.randint(1, max(1, yrs))))
    return Contract(salary=round(aav * rng.uniform(0.8, 1.15), 1), years=left, kind="guaranteed")
