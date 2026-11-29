"""Roster construction: the 26-man roster, lineup, rotation and bullpen."""
from __future__ import annotations

from .models import ACTIVE_ROSTER, LINEUP_SLOTS, MAX_PITCHERS, League, Player
from .ratings import LG, woba

SLOT_ORDER = ("C", "SS", "CF", "2B", "3B", "RF", "LF", "1B", "DH")   # fill scarce spots first


def bat_score(p: Player) -> float:
    return woba(p.bat) if p.bat else woba(LG) - 0.08


def fielder_score(p: Player, slot: str) -> float:
    """Value of playing p at slot: bat + glove (glove matters more up the middle)."""
    glove_w = {"C": 0.0016, "SS": 0.0016, "CF": 0.0014, "2B": 0.001, "3B": 0.001,
               "RF": 0.0007, "LF": 0.0006, "1B": 0.0003, "DH": 0.0}[slot]
    off_pos = 0 if p.pos == slot or slot == "DH" else 0.012
    return bat_score(p) + (p.defense - 50) * glove_w - off_pos


def counts(lg: League, abbr: str) -> tuple[int, int]:
    mlb = lg.roster(abbr, "MLB")
    pitchers = sum(1 for p in mlb if p.role in ("SP", "RP"))
    return len(mlb), pitchers


def roster_problems(lg: League, abbr: str) -> list[str]:
    mlb = lg.roster(abbr, "MLB")
    n, pitchers = counts(lg, abbr)
    hitters = [p for p in mlb if p.is_hitter]
    issues = []
    if n > ACTIVE_ROSTER:
        issues.append(f"{n} players on the active roster (max {ACTIVE_ROSTER}).")
    if n < ACTIVE_ROSTER:
        issues.append(f"Only {n} players on the active roster (need {ACTIVE_ROSTER}).")
    if pitchers > MAX_PITCHERS:
        issues.append(f"{pitchers} pitchers active (max {MAX_PITCHERS}).")
    if pitchers < 10:
        issues.append(f"Only {pitchers} pitchers active (need at least 10).")
    if not any(p.can_play("C") for p in hitters):
        issues.append("No catcher on the active roster.")
    if len(hitters) < 9:
        issues.append("Fewer than 9 position players active.")
    return issues


def auto_roster(lg: League, abbr: str) -> None:
    """Pick the best legal 26-man roster from the organization."""
    org = [p for p in lg.players.values() if p.org == abbr and p.level in ("MLB", "AAA", "AA")]
    for p in org:
        if p.level == "MLB":
            p.level = "AAA"
    chosen: list[Player] = []

    def take(cands, k):  # noqa: ANN001
        for p in cands:
            if k <= 0:
                break
            if p not in chosen:
                chosen.append(p)
                k -= 1

    sps = sorted([p for p in org if p.role in ("SP", "TWP")], key=lambda p: -p.ovr)
    take(sps, 5)
    rps = sorted([p for p in org if p.role in ("RP", "SP") and p not in chosen],
                 key=lambda p: -(p.ovr + (3 if p.role == "RP" else 0)))
    take(rps, 8)
    hitters = [p for p in org if p.is_hitter and p not in chosen]
    by_bat = sorted(hitters, key=lambda p: -p.ovr)
    take(sorted([p for p in hitters if p.pos == "C"], key=lambda p: -p.ovr), 2)
    take(sorted([p for p in hitters if p.can_play("SS")], key=lambda p: -p.ovr), 1)
    take(sorted([p for p in hitters if p.can_play("CF")], key=lambda p: -p.ovr), 1)
    # every position needs its own glove: cover the 8 fielding spots with distinct players
    covered: set[int] = set()
    for slot in ("C", "SS", "CF", "2B", "3B", "RF", "LF", "1B"):
        mine = [p for p in chosen if p.is_hitter and p.can_play(slot) and p.id not in covered]
        if mine:
            covered.add(max(mine, key=lambda p: p.ovr).id)
            continue
        extra = sorted([p for p in hitters if p.can_play(slot) and p not in chosen],
                       key=lambda p: -p.ovr)
        if extra:
            chosen.append(extra[0])
            covered.add(extra[0].id)
    n_hit = sum(1 for p in chosen if p.is_hitter and p.role != "TWP")
    take(by_bat, max(0, 13 - n_hit))
    take(by_bat, ACTIVE_ROSTER - len(chosen))
    for p in chosen:
        p.level = "MLB"
    auto_depth(lg, abbr)


def auto_lineup(lg: League, abbr: str) -> list[tuple[str, int]]:
    """Optimal position assignment (Hungarian algorithm), then a batting order."""
    from mlb_gm_sim.fit import _hungarian
    hitters = [p for p in lg.roster(abbr, "MLB") if p.is_hitter]
    slots = list(SLOT_ORDER)
    n = max(len(hitters), len(slots))
    BIG = 10.0
    cost = []
    for i in range(n):
        row = []
        for j in range(n):
            if i >= len(hitters) or j >= len(slots):
                row.append(0.0)                               # padding
            else:
                p, slot = hitters[i], slots[j]
                fs = fielder_score(p, slot)
                row.append(-fs if p.can_play(slot) else BIG - fs)
        cost.append(row)
    cols = _hungarian(cost)
    assign: dict[str, Player] = {}
    for i, j in enumerate(cols):
        if i < len(hitters) and j < len(slots):
            assign[slots[j]] = hitters[i]
    # batting order: best OBP leads off, best hitters 2-4, then descending
    nine = list(assign.items())

    def obp(p: Player) -> float:
        b = p.bat or LG
        return b["bb"] + b["b1"] + b["b2"] + b["b3"] + b["hr"]

    nine.sort(key=lambda sp: -bat_score(sp[1]))
    if len(nine) >= 4:
        lead = max(nine[:5], key=lambda sp: obp(sp[1]) + sp[1].speed / 2000)
        nine.remove(lead)
        nine.insert(0, lead)
    return [(slot, p.id) for slot, p in nine]


def auto_depth(lg: League, abbr: str) -> None:
    t = lg.teams[abbr]
    mlb = lg.roster(abbr, "MLB")
    t.lineup = auto_lineup(lg, abbr)
    sps = sorted([p for p in mlb if p.role in ("SP", "TWP")], key=lambda p: -p.ovr)
    rps = [p for p in mlb if p.role in ("SP", "RP") and p not in sps[:5]]
    t.rotation = [p.id for p in sps[:5]]
    if len(t.rotation) < 5:
        extra = sorted(rps, key=lambda p: -p.stamina)[: 5 - len(t.rotation)]
        t.rotation += [p.id for p in extra]
        rps = [p for p in rps if p.id not in t.rotation]
    t.bullpen = [p.id for p in sorted(rps, key=lambda p: -p.ovr)]


def validate_depth(lg: League, abbr: str) -> None:
    """Repair lineup/rotation/bullpen after roster moves (keeps manual choices when legal)."""
    t = lg.teams[abbr]
    mlb_ids = {p.id for p in lg.roster(abbr, "MLB")}
    lineup_ok = (len(t.lineup) == 9 and all(pid in mlb_ids for _, pid in t.lineup)
                 and len({pid for _, pid in t.lineup}) == 9
                 and sorted(s for s, _ in t.lineup) == sorted(LINEUP_SLOTS)
                 and all(lg.players[pid].can_play(s) or s == "DH" for s, pid in t.lineup))
    if t.auto_lineup or not lineup_ok:
        t.lineup = auto_lineup(lg, abbr)
    t.rotation = [pid for pid in t.rotation if pid in mlb_ids]
    t.bullpen = [pid for pid in t.bullpen if pid in mlb_ids and pid not in t.rotation]
    if t.auto_lineup or len(t.rotation) < 5:
        keep_closer = t.bullpen[0] if (t.bullpen and not t.auto_lineup) else None
        auto_depth(lg, abbr)
        if keep_closer and keep_closer in t.bullpen:
            t.bullpen.remove(keep_closer)
            t.bullpen.insert(0, keep_closer)
    else:
        missing = [p.id for p in lg.roster(abbr, "MLB")
                   if p.role in ("SP", "RP") and p.id not in t.rotation and p.id not in t.bullpen]
        t.bullpen += missing


def team_strength(lg: League, abbr: str) -> float:
    """Quick power rating: lineup + rotation + bullpen quality (about 30-70)."""
    P = lg.players
    t = lg.teams[abbr]
    if not t.lineup:
        return 40.0
    bat = sum(P[pid].ovr for _, pid in t.lineup) / 9
    rot = [P[pid].ovr for pid in t.rotation[:5] if pid in P] or [40]
    pen = sorted([P[pid].ovr for pid in t.bullpen if pid in P], reverse=True)[:6] or [40]
    return 0.5 * bat + 0.35 * sum(rot) / len(rot) + 0.15 * sum(pen) / len(pen)
