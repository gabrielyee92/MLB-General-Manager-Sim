"""End of season: awards, owner review, development, contracts, new year."""
from __future__ import annotations

import random

from mlb_gm_sim.gms import GM_BY_TEAM

from .models import Contract, League, Player
from .ratings import DOLLARS_PER_WAR, MIN_SALARY, estimate_potential, market_value, overall, \
    proj_war, shift_quality
from .roster import auto_roster
from .season import make_schedule, playoff_seeds, set_owner_goals


# ---------------------------------------------------------------------------
# Awards
# ---------------------------------------------------------------------------
def league_baselines(lg: League, year: int) -> tuple[float, float]:
    """(league wOBA, league RA9) for that season's simulated games."""
    t = {"PA": 0, "BB": 0, "H": 0, "2B": 0, "3B": 0, "HR": 0}
    runs = outs = 0
    for p in lg.players.values():
        st = p.stats.get(str(year), {})
        if "bat" in st:
            for k in t:
                t[k] += st["bat"][k]
        if "pit" in st:
            runs += st["pit"]["R"]
            outs += st["pit"]["OUTS"]
    single = t["H"] - t["2B"] - t["3B"] - t["HR"]
    lw = (0.69 * t["BB"] + 0.88 * single + 1.25 * t["2B"] + 1.58 * t["3B"] + 2.03 * t["HR"])
    return lw / max(1, t["PA"]), runs / max(1, outs / 3) * 9


def bat_season_war(p: Player, year: int, lg_woba: float) -> float:
    b = p.stats.get(str(year), {}).get("bat")
    if not b or not b["PA"]:
        return 0.0
    single = b["H"] - b["2B"] - b["3B"] - b["HR"]
    wo = (0.69 * b["BB"] + 0.88 * single + 1.25 * b["2B"] + 1.58 * b["3B"] + 2.03 * b["HR"]) / b["PA"]
    from .ratings import POS_ADJ
    pos = POS_ADJ.get(p.pos, 0) * b["PA"] / 600
    return ((wo - lg_woba) / 1.2 * b["PA"] + pos + 20 * b["PA"] / 600) / 10


def pit_season_war(p: Player, year: int, lg_ra9: float) -> float:
    q = p.stats.get(str(year), {}).get("pit")
    if not q or not q["OUTS"]:
        return 0.0
    ip = q["OUTS"] / 3
    ra9 = q["R"] / ip * 9
    rep = lg_ra9 * (1.25 if q["GS"] >= 5 else 1.12)
    return (rep - ra9) * ip / 9 / 10


def awards(lg: League) -> list[str]:
    year = lg.year
    lg_woba, lg_ra9 = league_baselines(lg, year)
    out = []
    for lname in ("AL", "NL"):
        pool = [p for p in lg.players.values()
                if p.org in lg.teams and lg.teams[p.org].league == lname]
        hitters = [p for p in pool if p.stats.get(str(year), {}).get("bat", {}).get("PA", 0) >= 450]
        pitchers = [p for p in pool if p.stats.get(str(year), {}).get("pit", {}).get("GS", 0) >= 20]

        def total(p):  # noqa: ANN001
            return bat_season_war(p, year, lg_woba) + pit_season_war(p, year, lg_ra9)

        if hitters or pitchers:
            mvp = max(hitters + pitchers, key=total)
            out.append(f"{lname} MVP: {mvp.name} ({lg.teams[mvp.org].name}, {total(mvp):.1f} WAR)")
        if pitchers:
            cy = max(pitchers, key=lambda p: pit_season_war(p, year, lg_ra9))
            out.append(f"{lname} Cy Young: {cy.name} ({lg.teams[cy.org].name}, "
                       f"{pit_season_war(cy, year, lg_ra9):.1f} pitching WAR)")
    lg.owner.setdefault("awards", {})[str(year)] = out
    return out


# ---------------------------------------------------------------------------
# Owner review
# ---------------------------------------------------------------------------
def owner_review(lg: League) -> str:
    abbr = lg.user_team
    t = lg.teams[abbr]
    made = any(abbr in s for s in lg.playoffs.get("seeds", {}).values())
    champ = lg.playoffs.get("champion") == abbr
    target = lg.owner.get("target")
    met = made if target == "playoffs" else t.wins >= int(target or 81)
    over = lg.payroll(abbr) - t.budget
    delta = (15 if met else -18) + (20 if champ else 0) + (5 if made else 0)
    if over > 0 and not t.unlimited:
        delta -= min(20, over / 2)
    conf = max(0, min(100, lg.owner.get("confidence", 60) + delta))
    lg.owner["confidence"] = conf
    verdict = ("thrilled" if conf >= 80 else "satisfied" if conf >= 55 else
               "concerned" if conf >= 30 else "furious")
    rec = {"year": lg.year, "wins": t.wins, "losses": t.losses, "goal": lg.owner.get("goal"),
           "met": met, "playoffs": made, "champion": champ, "confidence": conf,
           "payroll": lg.payroll(abbr), "budget": t.budget}
    lg.owner.setdefault("history", []).append(rec)
    msg = (f"Owner review: goal '{lg.owner.get('goal')}' {'met' if met else 'missed'}. "
           f"Ownership is {verdict} (confidence {conf}/100).")
    if conf <= 10:
        lg.owner["fired"] = True
        msg += " You have been relieved of your duties."
    return msg


# ---------------------------------------------------------------------------
# Development & contracts
# ---------------------------------------------------------------------------
def develop(p: Player, rng: random.Random) -> None:
    p.age += 1
    gap = p.pot - p.ovr
    if p.age <= 26:
        q = min(1.4, max(0.0, gap / 7)) * rng.uniform(0.3, 1.5)
    elif p.age <= 30:
        q = rng.uniform(-0.25, 0.25) + (0.2 if gap > 3 else 0)
    elif p.age <= 33:
        q = rng.uniform(-0.6, 0.05)
    else:
        q = rng.uniform(-1.0, -0.2)
    if p.bat:
        p.bat = shift_quality(p.bat, q, pitching=False)
        p.speed = max(20, min(80, p.speed - (2 if p.age >= 29 else 0) + rng.randint(-2, 2)))
        p.defense = max(20, min(80, p.defense + (1 if p.age <= 26 else -1 if p.age >= 30 else 0)))
    if p.pit:
        p.pit = shift_quality(p.pit, q, pitching=True)
    old_pot = p.pot
    p.ovr = overall(p)
    p.pot = max(p.ovr, estimate_potential(p) if p.age <= 26 else p.ovr, old_pot - 2)


def _arb_salary(p: Player) -> float:
    war = max(0.0, proj_war(p))
    frac = 0.16 + (p.service - 3) * 0.09
    return max(MIN_SALARY, round(war * DOLLARS_PER_WAR * frac + 1.0, 1))


def roll_contracts(lg: League, rng: random.Random) -> None:
    for p in list(lg.players.values()):
        if p.org not in lg.teams:
            continue
        if p.level == "MLB":
            p.service += 1
        c = p.contract
        if c.kind == "minor":
            if p.level in ("AA", "AAA") and p.service >= 6:
                p.org, p.level = "FA", "FA"          # minor-league free agent
            continue
        c.years -= 1
        if c.years > 0:
            if c.kind == "arb":
                c.salary = _arb_salary(p)
            elif c.kind == "pre-arb" and p.service >= 3:
                c.kind = "arb"
                c.salary = _arb_salary(p)
            continue
        # contract or team control is over
        if p.service < 6 and c.kind in ("pre-arb", "arb"):
            c.kind = "arb" if p.service >= 3 else "pre-arb"
            c.years = max(1, round(6 - p.service))
            c.salary = _arb_salary(p) if c.kind == "arb" else MIN_SALARY
            continue
        _expire(lg, p, rng)
    for t in lg.teams.values():
        for d in t.dead_money:
            d["years"] -= 1
        t.dead_money = [d for d in t.dead_money if d["years"] > 0]


def _expire(lg: League, p: Player, rng: random.Random) -> None:
    team = p.org
    if team != lg.user_team:
        gm = GM_BY_TEAM[team]
        aav, yrs = market_value(p)
        room = lg.teams[team].budget - lg.payroll(team)
        keep = p.ovr >= 52 and p.age <= 34 and aav <= room + p.contract.salary
        if keep and rng.random() < 0.35 + gm.r("fa_spending") * 0.03:
            p.contract = Contract(salary=aav, years=yrs, kind="guaranteed", estimated=False)
            if aav >= 10:
                lg.log(f"The {lg.teams[team].name} re-signed {p.name} ({yrs} yr / ${aav:.1f}M).")
            return
    else:
        lg.log(f"{p.name}'s contract expired; he's now a free agent (you can still bid).")
    p.org, p.level = "FA", "FA"
    p.contract = Contract(salary=0, years=0, kind="minor")


def retire(lg: League) -> list[str]:
    gone = []
    for pid, p in list(lg.players.items()):
        old = p.age >= 41 or (p.age >= 36 and p.ovr < 45) or (p.age >= 33 and p.ovr < 35)
        if p.level == "FA" and p.age >= 30 and p.ovr < 40:
            old = True
        if old and p.contract.kind != "guaranteed":
            if p.ovr >= 58:
                gone.append(p.name)
            del lg.players[pid]
    return gone


def start_offseason(lg: League) -> list[str]:
    """Run after the World Series. Returns headline messages."""
    rng = random.Random(f"{lg.seed}-{lg.year}-offseason")
    msgs = awards(lg)
    for m in msgs:
        lg.log(m)
    msgs.append(owner_review(lg))
    lg.log(msgs[-1])
    seeds = playoff_seeds(lg) if not lg.playoffs.get("seeds") else lg.playoffs["seeds"]
    for t in lg.teams.values():
        t.history.append({"year": lg.year, "wins": t.wins, "losses": t.losses,
                          "playoffs": any(t.abbr in s for s in seeds.values()),
                          "champion": lg.playoffs.get("champion") == t.abbr})
        # winning brings revenue; ownership adjusts the budget a little
        if t.budget_mode == "realistic":      # custom and unlimited budgets stay as set
            t.budget = round(t.budget * (1.03 if t.wins >= 90 else 0.99 if t.wins < 70 else 1.01), 1)
    for p in lg.players.values():
        develop(p, rng)
    roll_contracts(lg, rng)
    stars = retire(lg)
    if stars:
        lg.log("Retired: " + ", ".join(stars[:8]) + ".")
    lg.year += 1
    lg.phase, lg.day = "offseason", 0
    lg.fa_day = 1
    lg.fa_offers = {}
    lg.playoffs = {}
    for abbr in lg.teams:
        if abbr != lg.user_team:
            auto_roster(lg, abbr)
    lg.schedule = make_schedule(lg, random.Random(f"{lg.seed}-{lg.year}-schedule"))
    set_owner_goals(lg)
    lg.log(f"The {lg.year} offseason begins. Free agency is open.")
    return msgs
