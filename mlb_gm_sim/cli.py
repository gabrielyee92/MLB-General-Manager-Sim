"""Command-line interface for the MLB General Manager Simulation."""
from __future__ import annotations

import argparse
import csv
import random
import sys
import textwrap

from .fit import evaluate, optimal_assignment, rank_gms_for, rank_teams_for
from .gms import ALL_GMS, FORMER_GMS, GM_BY_TEAM, GMS
from .manager_fit import evaluate_manager, rank_managers_for, rank_teams_for_manager
from .managers import ALL_MANAGERS, FORMER_MANAGERS, MANAGER_BY_TEAM, MANAGERS
from .models import (GM, GM_ATTRS, MANAGER_ATTRS, PLAYSTYLE_ATTRS, FitResult, Manager,
                     ManagerFit, Team)
from .simulate import League, monte_carlo
from .teams import TEAM_BY_ABBR, TEAMS

W = 78


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------
def find_gm(query: str) -> GM:
    q = query.lower().strip()
    if q.upper() in GM_BY_TEAM:
        return GM_BY_TEAM[q.upper()]
    hits = [g for g in ALL_GMS if q in g.name.lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"No GM matches '{query}'. Try `python main.py gms`.")
    sys.exit(f"'{query}' matches several GMs: {', '.join(g.name for g in hits)}")


def find_team(query: str) -> Team:
    q = query.strip()
    if q.upper() in TEAM_BY_ABBR:
        return TEAM_BY_ABBR[q.upper()]
    hits = [t for t in TEAMS if q.lower() in t.name.lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"No team matches '{query}'. Try `python main.py teams`.")
    sys.exit(f"'{query}' matches several teams: {', '.join(t.abbr for t in hits)}")


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def bar(v: float, scale: int = 10, width: int = 10) -> str:
    n = round(v / scale * width)
    return "#" * n + "." * (width - n)


def header(title: str) -> None:
    print("=" * W)
    print(title.center(W))
    print("=" * W)


def wrap(text: str, indent: str = "  ") -> str:
    return textwrap.fill(text, W, initial_indent=indent, subsequent_indent=indent)


def print_fit(res: FitResult, detail: bool = True) -> None:
    current = (" (current GM)" if res.gm.runs(res.team.abbr)
               else " (former GM)" if res.gm.is_former and res.gm.team == res.team.abbr else "")
    print(f"\n{res.gm.name} -> {res.team.name}{current}")
    print(f"  Fit score: {res.score:5.1f}/100  [{bar(res.score, 100, 20)}]  Grade {res.grade}")
    if detail:
        comps = "  ".join(f"{k}:{v:+.2f}" for k, v in res.components.items())
        print(wrap(f"Components: {comps}"))
    if res.pros:
        print("  PROS")
        for p in res.pros:
            print(textwrap.fill(p, W, initial_indent="    + ", subsequent_indent="      "))
    if res.cons:
        print("  CONS")
        for c in res.cons:
            print(textwrap.fill(c, W, initial_indent="    - ", subsequent_indent="      "))


def print_gm_profile(g: GM) -> None:
    prefix = "FORMER " if g.is_former else "INTERIM " if g.status == "interim" else ""
    header(f"{g.name.upper()}  |  {prefix}{g.title}, {TEAM_BY_ABBR[g.team].name} (since {g.since})")
    if g.status_note:
        print(wrap(f"Status: {g.status_note}"))
    print(f"  Archetype: {g.archetype}")
    print(wrap(f"Background: {g.background}"))
    print()
    print(wrap(f"How they run a team: {g.style}"))
    print("\n  Signature moves:")
    for m in g.signature_moves:
        print(f"    * {m}")
    print("\n  Style ratings:")
    for k, label in GM_ATTRS.items():
        print(f"    {label:<40} {g.r(k):>2}  {bar(g.r(k))}")


def print_team_profile(t: Team) -> None:
    header(f"{t.name.upper()}  |  {t.full_division}  |  {t.market}-market")
    print(wrap(f"Playstyle: {t.identity}"))
    if t.notes:
        print(wrap(f"Note: {t.notes}"))
    print(f"\n  Competitive window: {t.window.upper()}")
    print(f"  Current GM: {GM_BY_TEAM[t.abbr].name}")
    m = MANAGER_BY_TEAM[t.abbr]
    print(f"  Manager:    {m.name}{manager_tag(m)}")
    print("\n  Organization:")
    for label, v in (("Payroll capacity", t.payroll_capacity), ("Ownership spending", t.owner_spend),
                     ("MLB roster talent", t.roster), ("Farm system", t.farm),
                     ("Analytics infrastructure", t.analytics_infra)):
        print(f"    {label:<28} {v:>2}  {bar(v)}")
    print("\n  Playstyle ratings:")
    for k, label in PLAYSTYLE_ATTRS.items():
        print(f"    {label:<28} {t.playstyle[k]:>2}  {bar(t.playstyle[k])}")
    print("\n  Biggest needs in a GM: " + ", ".join(GM_ATTRS[n] for n in t.needs))


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
def cmd_gms(_args) -> None:
    header("MLB BASEBALL OPERATIONS LEADERS")
    print(f"  {'GM':<20} {'Team':<5} {'Since':<6} {'Archetype':<24} {'Fit w/ own team':>6}")
    print("  " + "-" * (W - 4))
    for g in sorted(GMS, key=lambda g: g.name.split()[-1]):
        fit = evaluate(g, TEAM_BY_ABBR[g.team]).score
        tag = " (interim)" if g.status == "interim" else ""
        print(f"  {g.name:<20} {g.team:<5} {g.since:<6} {g.archetype:<24} {fit:6.1f}{tag}")
    print()
    print("  Former GMs (left their club during 2026; still scored as candidates):")
    for g in FORMER_GMS:
        print(wrap(f"{g.name} (ex-{g.team}, {g.archetype}): {g.status_note}"))


def cmd_teams(_args) -> None:
    header("MLB TEAMS")
    print(f"  {'Team':<24} {'Div':<11} {'Window':<8} {'$':>3} {'Own':>4} {'MLB':>4} {'Farm':>5} {'R&D':>4}")
    print("  " + "-" * (W - 4))
    for t in TEAMS:
        print(f"  {t.name:<24} {t.full_division:<11} {t.window:<8} {t.payroll_capacity:>3} "
              f"{t.owner_spend:>4} {t.roster:>4} {t.farm:>5} {t.analytics_infra:>4}")


def cmd_gm(args) -> None:
    g = find_gm(args.name)
    print_gm_profile(g)
    ranked = rank_teams_for(g, TEAMS)
    print("\n" + "-" * W)
    print(f"  WHERE {g.name.upper()} FITS ACROSS MLB")
    print("-" * W)
    for i, r in enumerate(ranked, 1):
        mark = ("  <- current team" if g.runs(r.team.abbr)
                else "  <- former team" if g.team == r.team.abbr else "")
        print(f"  {i:>2}. {r.team.name:<24} {r.score:5.1f}  {r.grade:<3} {bar(r.score, 100, 20)}{mark}")
    print("\n  BEST FITS")
    for r in ranked[: args.top]:
        print_fit(r, detail=False)
    print("\n  WORST FITS")
    for r in ranked[-args.bottom:]:
        print_fit(r, detail=False)


def cmd_team(args) -> None:
    t = find_team(args.team)
    print_team_profile(t)
    ranked = rank_gms_for(t, ALL_GMS)
    print("\n" + "-" * W)
    print(f"  WHICH GMs FIT THE {t.name.upper()}")
    print("-" * W)
    for i, r in enumerate(ranked, 1):
        mark = ("  <- current GM" if r.gm.runs(t.abbr)
                else "  <- former GM here" if r.gm.team == t.abbr else "")
        who = f"ex-{r.gm.team}" if r.gm.is_former else r.gm.team
        print(f"  {i:>2}. {r.gm.name:<20} ({who:<6}) {r.score:5.1f}  {r.grade:<3} "
              f"{bar(r.score, 100, 15)}{mark}")
    print("\n  TOP CANDIDATES")
    for r in ranked[: args.top]:
        print_fit(r, detail=False)
    current = next(r for r in ranked if r.gm.runs(t.abbr))
    if current not in ranked[: args.top]:
        print("\n  CURRENT GM")
        print_fit(current, detail=False)
    print_dugout(t, top=5)


def cmd_fit(args) -> None:
    g, t = find_gm(args.name), find_team(args.team)
    print_fit(evaluate(g, t), detail=True)


def cmd_matrix(args) -> None:
    header("GM FIT MATRIX - BEST TEAM FOR EVERY GM")
    print(f"  {'GM':<20} {'Current':<8} {'Fit':>5} {'Rank':>5}   {'Best fit':<24} {'Fit':>5}")
    print("  " + "-" * (W - 4))
    for g in GMS:
        ranked = rank_teams_for(g, TEAMS)
        cur_rank = next(i for i, r in enumerate(ranked, 1) if r.team.abbr == g.team)
        cur = ranked[cur_rank - 1]
        best = ranked[0]
        print(f"  {g.name:<20} {g.team:<8} {cur.score:5.1f} {cur_rank:>4}/30  "
              f"{best.team.name:<24} {best.score:5.1f}")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["GM"] + [t.abbr for t in TEAMS])
            for g in GMS:
                w.writerow([g.name] + [f"{evaluate(g, t).score:.1f}" for t in TEAMS])
        print(f"\n  Full 30x30 matrix written to {args.csv}")


def cmd_assign(_args) -> None:
    best = optimal_assignment(GMS, TEAMS)
    header("OPTIMAL LEAGUE-WIDE GM ASSIGNMENT (maximizes total fit)")
    print(f"  {'Team':<24} {'Current GM':<20} {'Fit':>5}   {'Optimal GM':<20} {'Fit':>5}")
    print("  " + "-" * (W - 4))
    tot_cur = tot_opt = 0.0
    gm_by_name = {g.name: g for g in GMS}
    for t in TEAMS:
        cur = GM_BY_TEAM[t.abbr]
        opt = gm_by_name[best[t.abbr]]
        fc = evaluate(cur, t, incumbent_bonus=False).score
        fo = evaluate(opt, t, incumbent_bonus=False).score
        tot_cur += fc
        tot_opt += fo
        flag = "" if cur is opt else "  *"
        print(f"  {t.name:<24} {cur.name:<20} {fc:5.1f}   {opt.name:<20} {fo:5.1f}{flag}")
    print("  " + "-" * (W - 4))
    print(f"  Average fit: current {tot_cur / 30:.1f}  ->  optimal {tot_opt / 30:.1f}"
          f"   (* = GM would change)")


def build_assignment(mode: str, swaps: list[str] | None, seed: int | None) -> dict[str, GM]:
    gm_by_name = {g.name: g for g in GMS}
    if mode == "optimal":
        assign = {abbr: gm_by_name[n] for abbr, n in optimal_assignment(GMS, TEAMS).items()}
    elif mode == "random":
        shuffled = GMS[:]
        random.Random(seed).shuffle(shuffled)
        assign = {t.abbr: g for t, g in zip(TEAMS, shuffled)}
    else:
        assign = dict(GM_BY_TEAM)
    for s in swaps or []:
        if "=" not in s:
            sys.exit(f"Bad --swap '{s}'. Use \"GM Name=ABBR\".")
        name, abbr = s.split("=", 1)
        g, t = find_gm(name), find_team(abbr)
        old_team = next(a for a, x in assign.items() if x is g)
        displaced = assign[t.abbr]
        assign[t.abbr], assign[old_team] = g, displaced
        print(f"  Swap: {g.name} -> {t.abbr}, {displaced.name} -> {old_team}")
    return assign


def cmd_simulate(args) -> None:
    assign = build_assignment(args.mode, args.swap, args.seed)
    league = League(TEAMS, assign, seed=args.seed)
    header(f"SIMULATING {args.seasons} SEASONS  |  GM assignment: {args.mode}")
    for season in league.run(args.seasons):
        print(f"\n--- {season.year} SEASON " + "-" * (W - 16))
        for div, rows in season.standings.items():
            line = "  ".join(f"{a} {w}" for a, w in rows)
            print(f"  {div:<11} {line}")
        for lg, seeds in season.playoff_teams.items():
            print(f"  {lg} playoff seeds: {', '.join(seeds)}")
        for rnd, w, l, sc in season.rounds:
            if args.verbose or rnd in ("World Series",) or "Championship" in rnd:
                print(f"    {rnd:<24} {w} def. {l} {sc}")
        champ = league.franchises[season.champion]
        print(f"  ** {season.year} CHAMPION: {champ.team.name} (GM {champ.gm.name}) **")
        if args.verbose:
            print("  Offseason moves:")
            for abbr, moves in season.moves.items():
                for m in moves:
                    print(f"    {abbr}: {m}")

    print("\n" + "=" * W)
    print("GM & MANAGER LEADERBOARD".center(W))
    print("=" * W)
    print(f"  {'GM':<18} {'Manager':<18} {'Team':<5} {'AvgW':>5} {'Playoffs':>8} "
          f"{'Pennants':>8} {'Titles':>6}")
    for r in league.gm_summary():
        print(f"  {r['gm']:<18} {r['manager']:<18} {r['team']:<5} {r['avg_wins']:5.1f} "
              f"{r['playoffs']:>8} {r['pennants']:>8} {r['titles']:>6}")


def cmd_compare(args) -> None:
    gm_by_name = {g.name: g for g in GMS}
    cur = dict(GM_BY_TEAM)
    opt = {a: gm_by_name[n] for a, n in optimal_assignment(GMS, TEAMS).items()}
    header(f"CURRENT vs OPTIMAL GMs  |  {args.runs} runs x {args.seasons} seasons")
    a = monte_carlo(TEAMS, cur, args.seasons, args.runs, args.seed)
    b = monte_carlo(TEAMS, opt, args.seasons, args.runs, args.seed)
    print(f"  {'Team':<5} {'Current GM':<20} {'Wins':>5} {'Title%':>7}   "
          f"{'Optimal GM':<20} {'Wins':>5} {'Title%':>7} {'dW':>5}")
    print("  " + "-" * (W - 2))
    rows = sorted(TEAMS, key=lambda t: b[t.abbr]["wins"] - a[t.abbr]["wins"], reverse=True)
    for t in rows:
        x, y = a[t.abbr], b[t.abbr]
        print(f"  {t.abbr:<5} {cur[t.abbr].name:<20} {x['wins']:5.1f} {x['title_rate']:7.1%}   "
              f"{opt[t.abbr].name:<20} {y['wins']:5.1f} {y['title_rate']:7.1%} "
              f"{y['wins'] - x['wins']:+5.1f}")


# ---------------------------------------------------------------------------
# Field managers
# ---------------------------------------------------------------------------
def find_manager(query: str) -> Manager:
    q = query.lower().strip()
    if q.upper() in MANAGER_BY_TEAM:
        return MANAGER_BY_TEAM[q.upper()]
    hits = [m for m in ALL_MANAGERS if q in m.name.lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"No manager matches '{query}'. Try `python main.py managers`.")
    sys.exit(f"'{query}' matches several managers: {', '.join(m.name for m in hits)}")


def manager_tag(m: Manager) -> str:
    return {"incoming": " (new for 2027)", "outgoing": " (not returning)",
            "former": " (former)"}.get(m.status, "")


def print_manager_fit(f: ManagerFit) -> None:
    here = (" (current manager)" if f.manager.runs(f.team.abbr)
            else " (former manager)" if f.manager.team == f.team.abbr else "")
    print(f"\n{f.manager.name} -> {f.team.name}{here}, working with GM {f.gm.name}")
    print(f"  Fit score: {f.score:5.1f}/100  [{bar(f.score, 100, 20)}]  Grade {f.grade}"
          f"   (team {f.team_score:+.2f}, GM {f.gm_score:+.2f})")
    for label, items, sym in (("PROS", f.pros, "+"), ("CONS", f.cons, "-")):
        if items:
            print(f"  {label}")
            for x in items:
                print(textwrap.fill(x, W, initial_indent=f"    {sym} ", subsequent_indent="      "))


def print_manager_profile(m: Manager) -> None:
    team = TEAM_BY_ABBR[m.team].name
    role = f"Former manager, {team}" if m.is_former else f"Manager, {team}{manager_tag(m)}"
    header(f"{m.name.upper()}  |  {role} (since {m.since})")
    if m.status_note:
        print(wrap(f"Status: {m.status_note}"))
    print(f"  Archetype: {m.archetype}")
    print(wrap(f"Background: {m.background}"))
    print()
    print(wrap(f"Dugout style: {m.style}"))
    print("\n  Highlights:")
    for h in m.highlights:
        print(f"    * {h}")
    print("\n  Ratings:")
    for k, label in MANAGER_ATTRS.items():
        print(f"    {label:<44} {m.r(k):>2}  {bar(m.r(k))}")


def cmd_managers(_args) -> None:
    header("MLB FIELD MANAGERS (the dugout)")
    print(f"  {'Manager':<20} {'Team':<5} {'Since':<6} {'Archetype':<22} {'GM':<17} {'Fit':>5}")
    print("  " + "-" * (W - 4))
    for m in sorted(MANAGERS, key=lambda m: m.name.split()[-1]):
        g = GM_BY_TEAM[m.team]
        f = evaluate_manager(m, TEAM_BY_ABBR[m.team], g)
        print(f"  {m.name:<20} {m.team:<5} {m.since:<6} {m.archetype:<22} "
              f"{g.name:<17} {f.score:5.1f}{manager_tag(m)}")
    print("\n  Former managers (replaced during 2026; still scored as candidates):")
    for m in FORMER_MANAGERS:
        print(wrap(f"{m.name} (ex-{m.team}, {m.archetype}): {m.status_note}"))


def cmd_manager(args) -> None:
    m = find_manager(args.name)
    print_manager_profile(m)
    ranked = rank_teams_for_manager(m, TEAMS, GM_BY_TEAM)
    print("\n" + "-" * W)
    print(f"  WHERE {m.name.upper()} FITS (team + that team's current GM)")
    print("-" * W)
    for i, f in enumerate(ranked, 1):
        mark = ("  <- current team" if m.runs(f.team.abbr)
                else "  <- former team" if m.team == f.team.abbr else "")
        print(f"  {i:>2}. {f.team.name:<24} {f.score:5.1f}  {f.grade:<3} "
              f"{bar(f.score, 100, 20)}{mark}")
    print("\n  BEST FITS")
    for f in ranked[: args.top]:
        print_manager_fit(f)
    print("\n  WORST FITS")
    for f in ranked[-args.bottom:]:
        print_manager_fit(f)


def print_dugout(t: Team, top: int) -> None:
    g, m = GM_BY_TEAM[t.abbr], MANAGER_BY_TEAM[t.abbr]
    print("\n" + "-" * W)
    print(f"  THE DUGOUT: {m.name}{manager_tag(m)} with GM {g.name}")
    print("-" * W)
    print_manager_fit(evaluate_manager(m, t, g))
    ranked = rank_managers_for(t, g, ALL_MANAGERS)
    print(f"\n  BEST MANAGER FITS FOR THE {t.name.upper()} (with {g.name})")
    for i, f in enumerate(ranked[:top], 1):
        who = f"ex-{f.manager.team}" if f.manager.is_former else f.manager.team
        print(f"  {i:>2}. {f.manager.name:<20} ({who:<6}) {f.score:5.1f}  {f.grade}")


def interactive() -> None:
    menu = {
        "1": ("List all GMs", lambda: cmd_gms(None)),
        "2": ("List all teams", lambda: cmd_teams(None)),
        "3": ("GM profile + where they fit", lambda: cmd_gm(argparse.Namespace(
            name=input("GM name: "), top=3, bottom=2))),
        "4": ("Team profile + best GM fits", lambda: cmd_team(argparse.Namespace(
            team=input("Team (abbr or name): "), top=3))),
        "5": ("Detailed fit: one GM, one team", lambda: cmd_fit(argparse.Namespace(
            name=input("GM name: "), team=input("Team: ")))),
        "6": ("Fit matrix (best team for every GM)", lambda: cmd_matrix(argparse.Namespace(csv=None))),
        "7": ("Optimal league-wide assignment", lambda: cmd_assign(None)),
        "8": ("Simulate seasons", lambda: cmd_simulate(argparse.Namespace(
            seasons=int(input("Seasons [5]: ") or 5),
            mode=input("GM assignment (current/optimal/random) [current]: ") or "current",
            swap=[s for s in [input("Optional swap, e.g. 'Friedman=PIT' (blank for none): ")] if s],
            seed=None, verbose=False))),
        "9": ("Monte Carlo: current vs optimal", lambda: cmd_compare(argparse.Namespace(
            seasons=5, runs=int(input("Runs [50]: ") or 50), seed=0))),
        "10": ("List all field managers", lambda: cmd_managers(None)),
        "11": ("Manager profile + where they fit", lambda: cmd_manager(argparse.Namespace(
            name=input("Manager name: "), top=3, bottom=2))),
    }
    while True:
        header("MLB GENERAL MANAGER SIMULATION")
        for k, (label, _) in menu.items():
            print(f"  {k}. {label}")
        print("  q. Quit")
        choice = input("\nChoose: ").strip().lower()
        if choice in ("q", "quit", "exit"):
            return
        if choice in menu:
            try:
                menu[choice][1]()
            except SystemExit as e:      # lookup errors shouldn't kill the menu
                print(e)
            input("\nPress Enter to continue...")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="main.py", description="MLB General Manager Simulation")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("gms", help="list all GMs").set_defaults(fn=cmd_gms)
    sub.add_parser("teams", help="list all teams").set_defaults(fn=cmd_teams)
    sub.add_parser("managers", help="list all field managers").set_defaults(fn=cmd_managers)

    s = sub.add_parser("manager", help="manager profile and where they fit on all 30 teams")
    s.add_argument("name"); s.add_argument("--top", type=int, default=3)
    s.add_argument("--bottom", type=int, default=2); s.set_defaults(fn=cmd_manager)

    s = sub.add_parser("gm", help="GM profile and where they fit on all 30 teams")
    s.add_argument("name"); s.add_argument("--top", type=int, default=3)
    s.add_argument("--bottom", type=int, default=2); s.set_defaults(fn=cmd_gm)

    s = sub.add_parser("team", help="team profile and which GMs fit it best")
    s.add_argument("team"); s.add_argument("--top", type=int, default=3); s.set_defaults(fn=cmd_team)

    s = sub.add_parser("fit", help="detailed fit for one GM and one team")
    s.add_argument("name"); s.add_argument("team"); s.set_defaults(fn=cmd_fit)

    s = sub.add_parser("matrix", help="best team for every GM")
    s.add_argument("--csv", help="write the full 30x30 matrix to a CSV file")
    s.set_defaults(fn=cmd_matrix)

    sub.add_parser("assign", help="optimal league-wide GM assignment").set_defaults(fn=cmd_assign)

    s = sub.add_parser("simulate", help="simulate seasons with GM-driven decisions")
    s.add_argument("--seasons", type=int, default=5)
    s.add_argument("--mode", choices=["current", "optimal", "random"], default="current")
    s.add_argument("--swap", action="append", help='move a GM, e.g. --swap "Friedman=PIT"')
    s.add_argument("--seed", type=int)
    s.add_argument("-v", "--verbose", action="store_true", help="show every round and offseason move")
    s.set_defaults(fn=cmd_simulate)

    s = sub.add_parser("compare", help="Monte Carlo: current vs optimal GM assignment")
    s.add_argument("--seasons", type=int, default=5)
    s.add_argument("--runs", type=int, default=50)
    s.add_argument("--seed", type=int, default=0)
    s.set_defaults(fn=cmd_compare)

    args = p.parse_args(argv)
    if not args.cmd:
        interactive()
    else:
        args.fn(args)
