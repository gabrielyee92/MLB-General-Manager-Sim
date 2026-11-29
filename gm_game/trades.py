"""Trades between the user and AI GMs (and AI-to-AI deadline deals)."""
from __future__ import annotations

from dataclasses import dataclass, field

from mlb_gm_sim.gms import GM_BY_TEAM

from .models import League, Player
from .roster import auto_roster, team_strength, validate_depth
from .valuation import trade_value


@dataclass
class TradeEval:
    accepted: bool
    message: str
    value_in: float            # to the AI club
    value_out: float
    needed: float              # how much more value the AI wants (0 if accepted)
    notes: list[str] = field(default_factory=list)


def _need_bonus(lg: League, abbr: str, p: Player) -> float:
    """Extra appeal if the incoming player fills a hole on the AI roster."""
    mlb = lg.roster(abbr, "MLB")
    if p.role in ("SP", "TWP"):
        rot = sorted([x.ovr for x in mlb if x.role in ("SP", "TWP")], reverse=True)[:5]
        weakest = rot[-1] if len(rot) >= 5 else 35
    elif p.role == "RP":
        pen = sorted([x.ovr for x in mlb if x.role == "RP"], reverse=True)[:6]
        weakest = pen[-1] if pen else 35
    else:
        same = [x.ovr for x in mlb if x.is_hitter and x.pos == p.pos]
        weakest = max(same) if same else 35
    return 0.15 if p.ovr >= weakest + 5 else 0.0


def evaluate(lg: League, ai_team: str, get_ids: list[int], give_ids: list[int]) -> TradeEval:
    """AI club `ai_team` receives `give_ids` (from the user) and sends `get_ids`."""
    gm = GM_BY_TEAM[ai_team]
    P = lg.players
    notes = []
    v_in = 0.0
    for pid in give_ids:
        p = P[pid]
        v = trade_value(p, gm, lg)
        v *= 1 + _need_bonus(lg, ai_team, p)
        v_in += v
    v_out = sum(trade_value(P[pid], gm, lg) for pid in get_ids)

    rebuilding = team_strength(lg, ai_team) < 47 and gm.r("patience") >= 6
    if rebuilding:
        old = [P[pid] for pid in give_ids if P[pid].age >= 31 and P[pid].contract.years >= 2]
        if old:
            notes.append(f"We're building for the future; {old[0].name}'s age and contract "
                         f"don't fit.")
            v_in -= 6 * len(old)

    # payroll check
    sal_in = sum(P[pid].contract.salary for pid in give_ids if P[pid].contract.kind != "minor")
    sal_out = sum(P[pid].contract.salary for pid in get_ids if P[pid].contract.kind != "minor")
    new_payroll = lg.payroll(ai_team) + sal_in - sal_out
    budget = lg.teams[ai_team].budget
    if sal_in > sal_out and new_payroll > budget * 1.04:
        notes.append(f"That would push our payroll to ${new_payroll:.0f}M, over our "
                     f"${budget:.0f}M budget.")
        return TradeEval(False, _voice(gm, "budget", notes), v_in, v_out,
                         round(new_payroll - budget, 1), notes)

    # roster sanity: don't gut a roster of all its pitchers etc.
    if len(give_ids) - len(get_ids) > 4:
        notes.append("We don't have room for that many players.")
        return TradeEval(False, _voice(gm, "roster", notes), v_in, v_out, 0, notes)

    # stars aren't given away just to dump salary
    stars = [P[pid] for pid in get_ids if P[pid].ovr >= 62]
    if stars and v_in < 8 * len(stars):
        notes.append(f"{stars[0].name} is a cornerstone player; I need real talent back.")
        return TradeEval(False, _voice(gm, "no", notes, 20), v_in, v_out, round(8 * len(stars) - v_in, 1),
                         notes)

    # willingness: aggressive traders accept thinner margins
    margin = 3.0 + 0.06 * max(v_out, 0) - (gm.r("trade_aggression") - 5) * 1.0
    if v_out <= 0 and v_in >= 0:
        margin = -0.5                         # they're happy to shed a bad contract
    needed = v_out + margin - v_in
    if needed <= 0:
        return TradeEval(True, _voice(gm, "yes", notes), v_in, v_out, 0, notes)
    return TradeEval(False, _voice(gm, "no", notes, needed), v_in, v_out, round(needed, 1),
                     notes)


def _voice(gm, kind: str, notes: list[str], needed: float = 0) -> str:  # noqa: ANN001
    name = gm.name
    if kind == "yes":
        return f"{name}: \"You've got a deal.\""
    if kind == "budget":
        return f"{name}: \"I can't take on that money.\" " + " ".join(notes)
    if kind == "roster":
        return f"{name}: \"{notes[0]}\""
    gap = "a little more" if needed < 5 else "quite a bit more" if needed < 20 else "a lot more"
    style = ""
    if gm.r("patience") >= 8:
        style = " We value our young players highly."
    elif gm.r("win_now") >= 9:
        style = " We're trying to win now; I need help this year."
    extra = (" " + " ".join(notes)) if notes else ""
    return f"{name}: \"Not enough. I'd need {gap} value to do that.{style}\"{extra}"


def execute(lg: League, team_a: str, ids_a: list[int], team_b: str, ids_b: list[int]) -> None:
    """team_a sends ids_a to team_b and receives ids_b."""
    P = lg.players
    for pid in ids_a:
        P[pid].org = team_b
        if P[pid].level == "MLB":
            P[pid].level = "AAA"
    for pid in ids_b:
        P[pid].org = team_a
        if P[pid].level == "MLB":
            P[pid].level = "AAA"
    for abbr in (team_a, team_b):
        if abbr == lg.user_team:
            # incoming players arrive in AAA; keep the active roster legal
            validate_depth(lg, abbr)
        else:
            auto_roster(lg, abbr)
    names_a = ", ".join(P[i].name for i in ids_a)
    names_b = ", ".join(P[i].name for i in ids_b)
    lg.log(f"TRADE: {lg.teams[team_a].name} send {names_a} to the {lg.teams[team_b].name} "
           f"for {names_b}.")


def propose(lg: League, ai_team: str, get_ids: list[int], give_ids: list[int]) -> TradeEval:
    ev = evaluate(lg, ai_team, get_ids, give_ids)
    if ev.accepted:
        execute(lg, lg.user_team, give_ids, ai_team, get_ids)
    return ev


def what_would_it_take(lg: League, ai_team: str, get_ids: list[int]) -> list[int] | None:
    """Ask the AI GM to build a package from the user's organization."""
    gm = GM_BY_TEAM[ai_team]
    mine = [p for p in lg.players.values() if p.org == lg.user_team
            and p.level in ("MLB", "AAA", "AA") and p.id not in get_ids]
    scored = [(trade_value(p, gm, lg), p) for p in mine]
    scored = [(v, p) for v, p in scored if v > 1]
    pkg: list[int] = []
    for _ in range(5):
        ev = evaluate(lg, ai_team, get_ids, pkg)
        if ev.accepted:
            return pkg
        cands = [(v, p) for v, p in scored if p.id not in pkg]
        if not cands:
            return None
        covers = [c for c in cands if c[0] >= ev.needed]
        v, p = min(covers, key=lambda c: c[0]) if covers else max(cands, key=lambda c: c[0])
        pkg.append(p.id)
    return pkg if evaluate(lg, ai_team, get_ids, pkg).accepted else None


# ---------------------------------------------------------------------------
# AI-to-AI trades at the deadline
# ---------------------------------------------------------------------------
def ai_deadline_trades(lg: League, rng) -> None:  # noqa: ANN001
    st = sorted((t for t in lg.teams.values() if t.abbr != lg.user_team),
                key=lambda t: t.wins - t.losses)
    sellers, buyers = st[:8], st[-10:]
    made = 0
    for seller in sellers:
        if made >= 5:
            break
        vets = sorted([p for p in lg.roster(seller.abbr, "MLB")
                       if p.age >= 28 and p.contract.years <= 2 and p.ovr >= 55],
                      key=lambda p: -p.ovr)
        if not vets:
            continue
        vet = vets[0]
        buyer = rng.choice(buyers)
        bgm = GM_BY_TEAM[buyer.abbr]
        if rng.random() > bgm.r("trade_aggression") / 10:
            continue
        need = trade_value(vet, GM_BY_TEAM[seller.abbr], lg)
        prospects = sorted([p for p in lg.players.values() if p.org == buyer.abbr
                            and p.level in ("AA", "AAA") and p.contract.kind == "minor"],
                           key=lambda p: trade_value(p, GM_BY_TEAM[seller.abbr], lg))
        pkg, tot = [], 0.0
        for p in prospects:
            if tot >= need:
                break
            pkg.append(p.id)
            tot += trade_value(p, GM_BY_TEAM[seller.abbr], lg)
        if pkg and tot >= need and len(pkg) <= 3:
            execute(lg, seller.abbr, [vet.id], buyer.abbr, pkg)
            made += 1
