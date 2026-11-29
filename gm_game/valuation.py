"""Player value for trades, free agency and re-signing, shaped by GM style."""
from __future__ import annotations

from mlb_gm_sim.models import GM

from .models import League, Player
from .ratings import DOLLARS_PER_WAR, proj_war

CONTROL_HORIZON = 6


def ovr_to_war(ovr: float, role: str) -> float:
    bump = 4 if role == "SP" else 0
    war = (ovr - 47 - bump) / 5.5 + 1.5
    return war / 3.0 if role == "RP" else war


def war_path(p: Player, years: int) -> list[float]:
    """Projected WAR for each of the next `years` seasons."""
    now = proj_war(p)
    target = ovr_to_war(p.pot, p.role)
    out = []
    w = now
    for i in range(years):
        age = p.age + i
        if age <= 27 and target > w:
            w += (target - w) * 0.35
        elif age >= 31:
            w -= 0.35 + 0.1 * (age - 31)
        out.append(max(-0.5, w))
    return out


def surplus_value(p: Player, gm: GM | None = None, lg: League | None = None) -> float:
    """Present value ($M) of a player's production minus what he's owed."""
    if p.level in ("AA", "AAA") and p.contract.kind == "minor":
        return prospect_value(p, gm)
    yrs = max(1, p.contract.years)
    if p.contract.kind in ("pre-arb", "arb"):
        yrs = max(yrs, 1)
    path = war_path(p, yrs)
    win_now = gm.r("win_now") if gm else 6
    total = 0.0
    for i, w in enumerate(path):
        salary = p.contract.salary
        if p.contract.kind == "pre-arb" and i >= 3:
            salary = max(salary, w * DOLLARS_PER_WAR * 0.3)
        elif p.contract.kind == "arb":
            salary = max(salary, w * DOLLARS_PER_WAR * (0.25 + 0.1 * i))
        val = w * DOLLARS_PER_WAR - salary
        disc = 0.9 ** i
        if i == 0:
            disc *= 1 + (win_now - 5) * 0.08          # win-now GMs crave this year
        else:
            disc *= 1 - (win_now - 5) * 0.03
        total += val * disc
    return total


def prospect_value(p: Player, gm: GM | None = None) -> float:
    patience = gm.r("patience") if gm else 6
    win_now = gm.r("win_now") if gm else 6
    peak = ovr_to_war(p.pot, p.role)
    if peak <= 0.3:
        return 0.5
    hit_rate = {"AAA": 0.55, "AA": 0.42}.get(p.level, 0.3) * (1.1 if p.age <= 22 else 1.0)
    years_away = 1 if p.level == "AAA" else 2
    val = 0.0
    for i in range(CONTROL_HORIZON):
        w = peak * min(1.0, 0.55 + 0.15 * i)
        val += (w * DOLLARS_PER_WAR * 0.85 - 0.8) * (0.9 ** (i + years_away))
    val *= hit_rate
    val *= 1 + (patience - 5) * 0.07 - (win_now - 5) * 0.04
    return max(0.5, val)


def trade_value(p: Player, gm: GM | None = None, lg: League | None = None) -> float:
    return surplus_value(p, gm, lg)
