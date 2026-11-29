"""Career setup, schedule, day-by-day simulation, standings and playoffs."""
from __future__ import annotations

import json
import random
from pathlib import Path

from mlb_gm_sim.gms import GM_BY_TEAM
from mlb_gm_sim.managers import MANAGER_BY_TEAM
from mlb_gm_sim.teams import TEAMS

from . import ai, draft, freeagency
from .models import UNLIMITED_BUDGET, Contract, League, Player, TeamState
from .roster import auto_roster, roster_problems, team_strength, validate_depth
from .sim import end_of_day, play_game, set_environment

DATA = Path(__file__).resolve().parent.parent / "data" / "players.json"
SEASON_DAYS = 162
DRAFT_DAY = 95          # All-Star break
DEADLINE_DAY = 120      # trade deadline (end of July)
FA_DAYS = 10


# ---------------------------------------------------------------------------
# New career
# ---------------------------------------------------------------------------
def team_budget(t) -> float:  # noqa: ANN001
    res = t.payroll_capacity * 0.6 + t.owner_spend * 0.4
    return round(70 + (res - 1) / 9 * 270, 1)


def realistic_budget(lg: League, abbr: str) -> float:
    """Budget from market size and ownership, never far below current payroll."""
    from mlb_gm_sim.teams import TEAM_BY_ABBR
    return round(max(team_budget(TEAM_BY_ABBR[abbr]), lg.payroll(abbr) * 1.03), 1)


def set_budget(lg: League, abbr: str, mode: str, amount: float | None = None) -> None:
    """mode: 'realistic', 'custom' (uses amount, $M) or 'unlimited'."""
    t = lg.teams[abbr]
    if mode == "unlimited":
        t.budget_mode, t.budget = "unlimited", UNLIMITED_BUDGET
    elif mode == "custom" and amount is not None:
        t.budget_mode, t.budget = "custom", round(max(1.0, float(amount)), 1)
    else:
        t.budget_mode, t.budget = "realistic", realistic_budget(lg, abbr)
    if abbr == lg.user_team:
        lg.owner["budget"] = t.budget


def load_players() -> dict[int, Player]:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    out = {}
    for d in raw["players"]:
        d = dict(d)
        d["contract"] = Contract(**d["contract"])
        out[d["id"]] = Player(**d)
    return out


def new_league(user_team: str, seed: int = 2027,
               budgets: dict[str, tuple[str, float | None]] | None = None) -> League:
    """budgets: optional {team: (mode, amount)}; teams not listed get realistic budgets."""
    players = load_players()
    lg = League(year=2027, phase="offseason", user_team=user_team, players=players, seed=seed)
    for t in TEAMS:
        lg.teams[t.abbr] = TeamState(
            abbr=t.abbr, name=t.name, league=t.league, division=t.division,
            budget=team_budget(t), gm=GM_BY_TEAM[t.abbr].name,
            manager=MANAGER_BY_TEAM[t.abbr].name)
    for abbr in lg.teams:
        auto_roster(lg, abbr)
        mode, amount = (budgets or {}).get(abbr, ("realistic", None))
        set_budget(lg, abbr, mode, amount)
    lg.teams[user_team].gm = "You"
    lg.schedule = make_schedule(lg, random.Random(seed))
    set_owner_goals(lg)
    lg.fa_day = 1
    lg.log(f"You take over as GM of the {lg.teams[user_team].name}. Free agency is open.")
    me = lg.teams[user_team]
    if me.budget_mode != "realistic":
        lg.log(f"Ownership has set your payroll budget: {me.budget_label()}.")
    return lg


def rng_for(lg: League, salt: str) -> random.Random:
    return random.Random(f"{lg.seed}-{lg.year}-{lg.day}-{salt}")


# ---------------------------------------------------------------------------
# Schedule: 162 days, three-game series, weighted toward division rivals
# ---------------------------------------------------------------------------
def make_schedule(lg: League, rng: random.Random) -> list[list[tuple[str, str]]]:
    teams = list(lg.teams.values())
    met: dict[tuple[str, str], int] = {}
    days: list[list[tuple[str, str]]] = []
    for _block in range(SEASON_DAYS // 3):
        pool = teams[:]
        rng.shuffle(pool)
        pairs = []
        while pool:
            a = pool.pop()
            weights = []
            for b in pool:
                w = 4.0 if (a.league, a.division) == (b.league, b.division) else \
                    1.6 if a.league == b.league else 0.7
                w /= 1 + met.get(tuple(sorted((a.abbr, b.abbr))), 0)
                weights.append(w)
            b = rng.choices(pool, weights)[0]
            pool.remove(b)
            key = tuple(sorted((a.abbr, b.abbr)))
            met[key] = met.get(key, 0) + 1
            pairs.append((a.abbr, b.abbr) if rng.random() < 0.5 else (b.abbr, a.abbr))
        for _ in range(3):
            days.append(list(pairs))
    return days


# ---------------------------------------------------------------------------
# Owner
# ---------------------------------------------------------------------------
def set_owner_goals(lg: League) -> None:
    abbr = lg.user_team
    ranks = sorted(lg.teams, key=lambda a: -team_strength(lg, a))
    rank = ranks.index(abbr) + 1
    if rank <= 8:
        goal, target = "Make the playoffs", "playoffs"
    elif rank <= 18:
        goal, target = "Finish at .500 or better", 81
    else:
        goal, target = "Win 70+ games and build the farm", 70
    lg.owner.update({"goal": goal, "target": target, "preseason_rank": rank,
                     "budget": lg.teams[abbr].budget})
    lg.owner.setdefault("confidence", 60)
    lg.owner.setdefault("history", [])


# ---------------------------------------------------------------------------
# Season flow
# ---------------------------------------------------------------------------
def can_start_season(lg: League) -> list[str]:
    return roster_problems(lg, lg.user_team)


def start_season(lg: League) -> None:
    rng = rng_for(lg, "fa-finish")
    while lg.fa_day and lg.fa_day <= FA_DAYS:
        freeagency.process_day(lg, rng)
    freeagency.close_offseason(lg)
    for abbr in lg.teams:
        if abbr != lg.user_team:
            ai.manage_roster(lg, abbr)
        else:
            validate_depth(lg, abbr)
        t = lg.teams[abbr]
        t.wins = t.losses = t.runs_for = t.runs_against = 0
        t.rotation_idx = 0
    for p in lg.players.values():
        p.fatigue, p.days_since_pitched = 0, 9
    set_owner_goals(lg)
    set_environment(lg)
    draft.make_class(lg, rng_for(lg, "draft-class"))
    lg.phase, lg.day, lg.results = "season", 0, []
    lg.log(f"Opening Day {lg.year}! Owner's goal: {lg.owner['goal']}.")


def blocking_event(lg: League) -> str | None:
    """Something the user must handle before simming further."""
    if lg.phase == "season" and lg.draft.get("active"):
        return "draft"
    return None


def sim_day(lg: League) -> list[dict]:
    if lg.phase != "season" or lg.day >= SEASON_DAYS or blocking_event(lg):
        return []
    lg.day += 1
    rng = rng_for(lg, "games")
    for abbr in lg.teams:
        if abbr == lg.user_team:
            if roster_problems(lg, abbr):
                ai.fix_roster(lg, abbr)
            validate_depth(lg, abbr)
        elif lg.day % 7 == 1:
            ai.manage_roster(lg, abbr)
    out = []
    for away, home in lg.schedule[lg.day - 1]:
        r = play_game(lg, lg.teams[away], lg.teams[home], rng)
        a, h = lg.teams[away], lg.teams[home]
        a.runs_for += r["away_runs"]
        a.runs_against += r["home_runs"]
        h.runs_for += r["home_runs"]
        h.runs_against += r["away_runs"]
        (h if r["winner"] == home else a).wins += 1
        (a if r["winner"] == home else h).losses += 1
        out.append(r)
    end_of_day(lg)
    lg.results = (out + lg.results)[:600]
    if lg.day == DRAFT_DAY - 1:
        draft.open_draft(lg)
    if lg.day == DEADLINE_DAY:
        ai.deadline_deals(lg, rng_for(lg, "deadline"))
        lg.log("The trade deadline has passed. Trades reopen after the World Series.")
    if lg.day >= SEASON_DAYS:
        start_playoffs(lg)
    return out


def sim_days(lg: League, n: int) -> int:
    played = 0
    for _ in range(n):
        if lg.phase != "season" or blocking_event(lg):
            break
        sim_day(lg)
        played += 1
    return played


def trades_open(lg: League) -> bool:
    return lg.phase == "offseason" or (lg.phase == "season" and lg.day < DEADLINE_DAY)


# ---------------------------------------------------------------------------
# Standings & playoffs
# ---------------------------------------------------------------------------
def standings(lg: League) -> dict[str, list[TeamState]]:
    out: dict[str, list[TeamState]] = {}
    for t in lg.teams.values():
        out.setdefault(f"{t.league} {t.division}", []).append(t)
    for k in out:
        out[k].sort(key=lambda t: (-(t.wins - t.losses), -(t.runs_for - t.runs_against)))
    return dict(sorted(out.items()))


def playoff_seeds(lg: League) -> dict[str, list[str]]:
    seeds = {}
    st = standings(lg)

    def key(t):  # noqa: ANN001
        return (t.wins - t.losses, t.runs_for - t.runs_against)

    for lgname in ("AL", "NL"):
        leaders = [st[f"{lgname} {d}"][0] for d in ("East", "Central", "West")]
        leaders.sort(key=key, reverse=True)
        rest = sorted([t for t in lg.teams.values() if t.league == lgname and t not in leaders],
                      key=key, reverse=True)
        seeds[lgname] = [t.abbr for t in leaders + rest[:3]]
    return seeds


ROUNDS = [("Wild Card", 3), ("Division Series", 5), ("Championship Series", 7),
          ("World Series", 7)]


def start_playoffs(lg: League) -> None:
    seeds = playoff_seeds(lg)
    lg.phase = "playoffs"
    lg.playoffs = {"seeds": seeds, "round": 0, "series": [], "done": [], "champion": None}
    lg.playoffs["series"] = _round_matchups(lg, 0, {})
    made = any(lg.user_team in s for s in seeds.values())
    lg.log("Regular season over. " + ("You're in the playoffs!" if made
                                      else "Your club missed the playoffs."))


def _round_matchups(lg: League, rnd: int, winners: dict) -> list[dict]:
    seeds = lg.playoffs["seeds"]
    out = []
    if rnd == 0:
        for lgname in ("AL", "NL"):
            s = seeds[lgname]
            out += [{"lg": lgname, "hi": s[2], "lo": s[5]}, {"lg": lgname, "hi": s[3], "lo": s[4]}]
    elif rnd == 1:
        for lgname in ("AL", "NL"):
            s = seeds[lgname]
            out += [{"lg": lgname, "hi": s[0], "lo": winners[(lgname, 1)]},
                    {"lg": lgname, "hi": s[1], "lo": winners[(lgname, 0)]}]
    elif rnd == 2:
        for lgname in ("AL", "NL"):
            a, b = winners[(lgname, 0)], winners[(lgname, 1)]
            hi, lo = sorted((a, b), key=lambda x: seeds[lgname].index(x))
            out.append({"lg": lgname, "hi": hi, "lo": lo})
    else:
        a, b = winners[("AL", 0)], winners[("NL", 0)]
        ta, tb = lg.teams[a], lg.teams[b]
        hi, lo = (a, b) if (ta.wins - ta.losses) >= (tb.wins - tb.losses) else (b, a)
        out.append({"lg": "MLB", "hi": hi, "lo": lo})
    return out


def sim_playoff_round(lg: League) -> None:
    if lg.phase != "playoffs" or lg.playoffs.get("champion"):
        return
    rnd = lg.playoffs["round"]
    name, games = ROUNDS[rnd]
    rng = rng_for(lg, f"post-{rnd}")
    winners: dict = {}
    counters: dict[str, int] = {}
    for s in lg.playoffs["series"]:
        need = games // 2 + 1
        w = {s["hi"]: 0, s["lo"]: 0}
        log = []
        g = 0
        while max(w.values()) < need:
            g += 1
            home = s["hi"] if g in (1, 2, 5, 7) or games == 3 else s["lo"]
            away = s["lo"] if home == s["hi"] else s["hi"]
            for abbr in (home, away):
                validate_depth(lg, abbr)
            r = play_game(lg, lg.teams[away], lg.teams[home], rng, bucket="post")
            end_of_day(lg)
            w[r["winner"]] += 1
            log.append(r)
        win = max(w, key=w.get)
        lose = s["lo"] if win == s["hi"] else s["hi"]
        idx = counters.get(s["lg"], 0)
        counters[s["lg"]] = idx + 1
        winners[(s["lg"] if s["lg"] != "MLB" else "MLB", idx)] = win
        lg.playoffs["done"].append({"round": name, "winner": win, "loser": lose,
                                    "score": f"{w[win]}-{w[lose]}",
                                    "games": [(x["away"], x["away_runs"], x["home"], x["home_runs"])
                                              for x in log]})
        if lg.user_team in (win, lose):
            lg.log(f"{name}: {lg.teams[win].name} beat {lg.teams[lose].name} {w[win]}-{w[lose]}.")
    if rnd == 3:
        champ = winners[("MLB", 0)]
        lg.playoffs["champion"] = champ
        lg.log(f"The {lg.teams[champ].name} win the {lg.year} World Series!")
        return
    lg.playoffs["round"] = rnd + 1
    lg.playoffs["series"] = _round_matchups(lg, rnd + 1, winners)
