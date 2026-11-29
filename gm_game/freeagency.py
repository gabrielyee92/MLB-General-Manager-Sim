"""Free agency, contract extensions and releases."""
from __future__ import annotations

import random

from mlb_gm_sim.gms import GM_BY_TEAM

from .models import Contract, League, Player
from .ratings import market_value
from .roster import team_strength

FA_DAYS = 10


def asking(lg: League, p: Player) -> tuple[float, int]:
    aav, yrs = market_value(p)
    if lg.phase == "offseason" and lg.fa_day:
        f = max(0.78, 1.12 - 0.04 * (lg.fa_day - 1))
    else:
        f = 0.75                       # leftovers during the season come cheap
    return max(0.78, round(aav * f, 1)), yrs


def free_agents(lg: League) -> list[Player]:
    return sorted([p for p in lg.players.values() if p.level == "FA"], key=lambda p: -p.ovr)


def budget_room(lg: League, abbr: str) -> float:
    return lg.teams[abbr].budget - lg.payroll(abbr)


def _replacement_level(lg: League, abbr: str, p: Player,
                       cache: dict | None = None) -> float:
    """OVR of the player this signing would replace on that roster."""
    mlb = cache[abbr] if cache is not None else lg.roster(abbr, "MLB")
    if p.role in ("SP", "TWP"):
        pool = sorted([x.ovr for x in mlb if x.role in ("SP", "TWP")], reverse=True)
        return pool[4] if len(pool) >= 5 else 35
    if p.role == "RP":
        pool = sorted([x.ovr for x in mlb if x.role == "RP"], reverse=True)
        return pool[5] if len(pool) >= 6 else 35
    same = [x.ovr for x in mlb if x.is_hitter and any(x.can_play(s) and p.can_play(s)
                                                      for s in ("C", "1B", "2B", "3B", "SS", "LF",
                                                                "CF", "RF"))]
    return min(same) if same else 35


# ---------------------------------------------------------------------------
# Offers
# ---------------------------------------------------------------------------
def make_offer(lg: League, abbr: str, pid: int, aav: float, years: int) -> str:
    p = lg.players[pid]
    if p.level != "FA":
        return f"{p.name} is not a free agent."
    if not 1 <= years <= 10:
        return "Contracts must be 1-10 years."
    if aav < 0.78:
        return "Offers must be at least the league minimum ($0.78M)."
    t = lg.teams[abbr]
    if not t.unlimited and lg.payroll(abbr) + aav > t.budget * 1.15:
        return (f"That would put payroll at ${lg.payroll(abbr) + aav:.1f}M, more than 15% over "
                f"your ${t.budget:.0f}M budget. Ownership won't approve it.")
    ask, _ = asking(lg, p)
    if lg.phase != "offseason" or not lg.fa_day:
        # outside the bidding window: no competition, decides immediately
        if aav >= ask:
            sign(lg, p, abbr, aav, years)
            return f"{p.name} accepted: {years} yr / ${aav:.1f}M per year."
        return f"{p.name} turned it down. He's asking for about ${ask:.1f}M per year."
    offers = lg.fa_offers.setdefault(pid, [])
    offers[:] = [o for o in offers if o["team"] != abbr]
    offers.append({"team": abbr, "aav": round(aav, 2), "years": years, "day": lg.fa_day})
    return (f"Offer submitted to {p.name}: {years} yr / ${aav:.1f}M. He'll decide as free "
            f"agency advances (he's asking about ${ask:.1f}M).")


def withdraw(lg: League, abbr: str, pid: int) -> None:
    if pid in lg.fa_offers:
        lg.fa_offers[pid] = [o for o in lg.fa_offers[pid] if o["team"] != abbr]


def sign(lg: League, p: Player, abbr: str, aav: float, years: int) -> None:
    p.org = abbr
    p.level = "AAA"
    p.contract = Contract(salary=round(aav, 2), years=years, kind="guaranteed", estimated=False)
    lg.fa_offers.pop(p.id, None)
    who = "You" if abbr == lg.user_team else lg.teams[abbr].name
    if abbr == lg.user_team or aav >= 8:
        lg.log(f"{who} signed {p.name} ({p.role if p.role != 'H' else p.pos}, OVR {p.ovr}): "
               f"{years} yr / ${aav:.1f}M.")
    if abbr == lg.user_team:
        lg.log(f"{p.name} is in Triple-A; promote him on the Roster page.")


def _ai_offers(lg: League, rng: random.Random) -> None:
    fas = [p for p in free_agents(lg) if p.ovr >= 42][:140]
    rosters: dict[str, list[Player]] = {a: [] for a in lg.teams}
    for x in lg.players.values():
        if x.level == "MLB" and x.org in rosters:
            rosters[x.org].append(x)
    rooms = {a: budget_room(lg, a) for a in lg.teams}
    committed = {a: 0.0 for a in lg.teams}
    made = {a: 0 for a in lg.teams}
    for p in fas:
        ask, yrs = asking(lg, p)
        market, _ = market_value(p)
        for abbr in lg.teams:
            if abbr == lg.user_team or made[abbr] >= 3:
                continue
            gm = GM_BY_TEAM[abbr]
            gain = p.ovr - _replacement_level(lg, abbr, p, rosters)
            if gain < 3:
                continue
            room = rooms[abbr] - committed[abbr]
            bid = market * (0.9 + (gm.r("fa_spending") - 5) * 0.03 + rng.uniform(0, 0.08))
            if bid > room:
                continue
            want = gm.r("fa_spending") / 10 * min(1.0, gain / 8)
            if gm.r("win_now") >= 7:
                want *= 1.25
            if lg.teams[abbr].unlimited:          # money is no object
                want = min(1.0, want * 1.6 + 0.15)
                bid *= 1.08
            if rng.random() > want:
                continue
            years = max(1, yrs + (1 if gm.r("risk_tolerance") >= 8 else 0)
                        - (1 if gm.r("efficiency") >= 9 and yrs > 2 else 0))
            offers = lg.fa_offers.setdefault(p.id, [])
            offers[:] = [o for o in offers if o["team"] != abbr]
            offers.append({"team": abbr, "aav": round(bid, 2), "years": years, "day": lg.fa_day})
            committed[abbr] += bid
            made[abbr] += 1


def _decide(lg: League, rng: random.Random) -> None:
    strength: dict[str, float] = {}
    for pid in list(lg.fa_offers):
        offers = lg.fa_offers.get(pid) or []
        p = lg.players.get(pid)
        if not offers or p is None or p.level != "FA":
            lg.fa_offers.pop(pid, None)
            continue
        ask, _ = asking(lg, p)

        def score(o):  # noqa: ANN001
            if o["team"] not in strength:
                strength[o["team"]] = team_strength(lg, o["team"])
            contender = (strength[o["team"]] - 50) * 0.006
            return o["aav"] * (o["years"] ** 0.75) * (1 + contender)

        best = max(offers, key=score)
        ready = best["aav"] >= ask * 0.97 or (lg.fa_day >= 6 and best["aav"] >= ask * 0.85)
        if ready and rng.random() < 0.85:
            for o in offers:
                if o["team"] == lg.user_team and o is not best:
                    lg.log(f"{p.name} signed elsewhere; your offer was not the best.")
            sign(lg, p, best["team"], best["aav"], best["years"])


def process_day(lg: League, rng: random.Random) -> None:
    """Advance the free-agency window by one day."""
    if lg.phase != "offseason" or not lg.fa_day:
        return
    _ai_offers(lg, rng)
    _decide(lg, rng)
    lg.fa_day += 1
    if lg.fa_day > FA_DAYS:
        lg.fa_day = 0
        lg.log("The main free-agency window has closed. Remaining free agents can still be "
               "signed at lower prices.")


def close_offseason(lg: League) -> None:
    lg.fa_day = 0
    for pid, offers in list(lg.fa_offers.items()):
        p = lg.players.get(pid)
        if p and p.level == "FA" and offers:
            best = max(offers, key=lambda o: o["aav"] * o["years"] ** 0.75)
            sign(lg, p, best["team"], best["aav"], best["years"])
    lg.fa_offers.clear()


# ---------------------------------------------------------------------------
# Extensions & releases (user's own players)
# ---------------------------------------------------------------------------
def extension_ask(p: Player) -> tuple[float, int]:
    aav, yrs = market_value(p)
    if p.contract.kind in ("pre-arb", "arb"):
        aav *= 0.8                     # trading free-agent years for security
    return round(max(0.78, aav), 1), yrs


def extend(lg: League, pid: int, aav: float, years: int) -> str:
    p = lg.players[pid]
    if p.org != lg.user_team:
        return "You can only extend your own players."
    if p.contract.kind == "minor":
        return "Minor leaguers can't be extended yet."
    ask, ask_yrs = extension_ask(p)
    total_ok = aav * years >= ask * min(years, ask_yrs) * 0.98
    if aav >= ask * 0.95 and total_ok:
        p.contract = Contract(salary=round(aav, 2), years=years, kind="guaranteed",
                              estimated=False)
        lg.log(f"You extended {p.name}: {years} yr / ${aav:.1f}M per year.")
        return f"{p.name} signed the extension!"
    return (f"{p.name}'s camp declined. They're looking for about ${ask:.1f}M per year "
            f"over {ask_yrs} years.")


def release(lg: League, pid: int) -> str:
    p = lg.players[pid]
    t = lg.teams[p.org]
    if p.contract.kind in ("guaranteed", "arb") and p.contract.years > 0:
        t.dead_money.append({"name": p.name, "salary": p.contract.salary,
                             "years": p.contract.years})
    owed = p.contract.salary * p.contract.years if p.contract.kind in ("guaranteed", "arb") else 0
    p.org, p.level = "FA", "FA"
    p.contract = Contract(salary=0, years=0, kind="minor")
    lg.log(f"{t.name} released {p.name}" + (f" (${owed:.1f}M still owed)." if owed else "."))
    return f"Released {p.name}."
