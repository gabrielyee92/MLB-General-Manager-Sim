"""Amateur draft at the All-Star break.

Real amateur prospects aren't in MLB's Stats API, so each draft class is
generated (fictional names). Scouted potential carries hidden error, so the
user can find steals or draft busts; AI clubs draft using their real GM's
scouting rating.
"""
from __future__ import annotations

import random

from mlb_gm_sim.gms import GM_BY_TEAM

from .models import Contract, League, Player
from .ratings import LG, overall, shift_quality

ROUNDS = 5
FIRST = ["Jake", "Tyler", "Mason", "Cole", "Luis", "Diego", "Ethan", "Carter", "Bryce", "Owen",
         "Mateo", "Jaxon", "Aiden", "Nolan", "Gavin", "Eli", "Roman", "Kai", "Miles", "Josiah",
         "Andrés", "Kenji", "Dante", "Chase", "Wyatt", "Brody", "Rafael", "Hudson", "Trey", "Isaiah",
         "Marcus", "Colby", "Damian", "Felix", "Grant", "Jalen", "Reid", "Silas", "Theo", "Xavier"]
LAST = ["Holloway", "Marquez", "Whitfield", "Okafor", "Brennan", "Castillo", "Pruitt", "Vance",
        "Delgado", "Kessler", "Lindqvist", "Arceneaux", "Bautista", "Calloway", "Draper", "Ellery",
        "Fontaine", "Galloway", "Haskins", "Iwata", "Jennings", "Kowalski", "Landry", "Mercado",
        "Navarro", "Oyelaran", "Pacheco", "Quintero", "Rourke", "Saldana", "Thibodeaux", "Underwood",
        "Valdez", "Whitaker", "Yarbrough", "Zamora", "Beckett", "Corcoran", "Dunleavy", "Espinal"]
POS = ["SS", "CF", "C", "3B", "2B", "RF", "LF", "1B", "P", "P", "P", "P"]


def make_class(lg: League, rng: random.Random) -> None:
    pool = []
    n = ROUNDS * 30 + 40
    for i in range(n):
        pid = lg.next_id
        lg.next_id += 1
        college = rng.random() < 0.55
        age = rng.randint(20, 22) if college else rng.randint(17, 19)
        # potential: a few future stars, lots of organizational depth
        pot = int(min(78, max(38, rng.gauss(50, 7) + (8 if i < 15 else 3 if i < 45 else 0))))
        pos = rng.choice(POS)
        role = "H"
        p = Player(id=pid, name=f"{rng.choice(FIRST)} {rng.choice(LAST)}", age=age,
                   pos=pos if pos != "P" else "P", org="", level="DRAFT",
                   bats=rng.choice("RRL"), throws=rng.choice("RRRL"))
        gap = (pot - 50) / 8
        current_q = gap - (2.4 if college else 3.4)        # far from the majors
        if pos == "P":
            role = "SP" if rng.random() < 0.6 else "RP"
            p.pit = shift_quality(LG, current_q, pitching=True)
            p.stamina = rng.uniform(16, 24) if role == "SP" else rng.uniform(4, 6)
        else:
            p.bat = shift_quality(LG, current_q, pitching=False)
            p.speed = rng.randint(30, 75)
            p.defense = rng.randint(35, 72)
        p.role = role
        p.ovr = overall(p)
        p.pot = max(p.ovr + 5, pot)
        p.scout_error = int(rng.gauss(0, 5))
        p.contract = Contract(salary=0.05, years=6, kind="minor", estimated=False)
        p.real = "College" if college else "High school"
        lg.players[pid] = p
        pool.append(pid)
    lg.draft = {"active": False, "pool": pool, "order": [], "pick": 0, "picks": []}


def scouted_pot(p: Player) -> int:
    return int(max(20, min(80, p.pot + p.scout_error)))


def open_draft(lg: League) -> None:
    if not lg.draft or lg.draft.get("done"):
        return
    # worst record picks first
    order = sorted(lg.teams.values(), key=lambda t: (t.wins - t.losses, t.runs_for - t.runs_against))
    lg.draft["order"] = [t.abbr for t in order] * ROUNDS
    lg.draft["pick"] = 0
    lg.draft["active"] = True
    lg.log("The MLB Draft is underway at the All-Star break.")
    advance_to_user(lg)


def on_clock(lg: League) -> str | None:
    d = lg.draft
    if not d.get("active") or d["pick"] >= len(d["order"]):
        return None
    return d["order"][d["pick"]]


def _make_pick(lg: League, abbr: str, pid: int) -> None:
    d = lg.draft
    p = lg.players[pid]
    p.org = abbr
    p.level = "AA"
    d["pool"].remove(pid)
    rnd = d["pick"] // 30 + 1
    d["picks"].append({"pick": d["pick"] + 1, "round": rnd, "team": abbr, "id": pid,
                       "name": p.name, "pos": p.pos if p.role == "H" else p.role,
                       "scouted_pot": scouted_pot(p)})
    if abbr == lg.user_team or rnd == 1:
        lg.log(f"Draft pick {d['pick'] + 1}: {lg.teams[abbr].name} select {p.name} "
               f"({p.pos if p.role == 'H' else p.role}, {p.real}).")
    d["pick"] += 1


def ai_pick(lg: League, abbr: str, rng: random.Random) -> None:
    gm = GM_BY_TEAM[abbr]
    noise = (11 - gm.r("scouting")) * 1.3
    pool = [lg.players[i] for i in lg.draft["pool"]]
    best = max(pool, key=lambda p: p.pot + rng.gauss(0, noise) - (p.age - 18) * 0.3)
    _make_pick(lg, abbr, best.id)


def user_pick(lg: League, pid: int) -> None:
    if on_clock(lg) != lg.user_team:
        return
    _make_pick(lg, lg.user_team, pid)
    advance_to_user(lg)


def advance_to_user(lg: League, auto_user: bool = False) -> None:
    rng = random.Random(f"{lg.seed}-{lg.year}-draft")
    while True:
        team = on_clock(lg)
        if team is None:
            finish(lg)
            return
        if team == lg.user_team:
            if not auto_user:
                return
            best = max(lg.draft["pool"], key=lambda i: scouted_pot(lg.players[i]))
            _make_pick(lg, team, best)
            continue
        ai_pick(lg, team, rng)


def finish(lg: League) -> None:
    d = lg.draft
    d["active"] = False
    d["done"] = True
    for pid in list(d["pool"]):          # undrafted players go home
        lg.players.pop(pid, None)
    d["pool"] = []
    lg.log("The draft is complete.")
