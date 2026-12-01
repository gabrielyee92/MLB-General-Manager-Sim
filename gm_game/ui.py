"""Streamlit pages for the GM career mode."""
from __future__ import annotations

import gzip
import json

import pandas as pd
import streamlit as st

from mlb_gm_sim.gms import GM_BY_TEAM
from mlb_gm_sim.managers import MANAGER_BY_TEAM
from mlb_gm_sim.teams import TEAM_BY_ABBR, TEAMS

from . import draft, freeagency, offseason, season, trades
from .models import LINEUP_SLOTS, League, Player
from .ratings import component_ratings, market_value
from .roster import auto_roster, roster_problems, team_strength, validate_depth

TEAM_NAMES = {t.abbr: t.name for t in TEAMS}


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------
BRAND_NOTE = (
    "Yee GM Sim is created and owned by [Yee Studios](https://yee-platform.vercel.app/). "
    "It is not affiliated with or endorsed by Major League Baseball, its clubs or the "
    "MLB Players Association.")


def get_lg() -> League | None:
    return st.session_state.get("lg")


def need_league() -> League:
    lg = get_lg()
    if lg is None:
        st.info("Start or load a career on the **Front Office** page first.")
        st.stop()
    return lg


def money(x: float) -> str:
    return f"${x:,.1f}M"


def flash(msg: str, kind: str = "info") -> None:
    st.session_state["flash"] = (kind, msg)


def show_flash() -> None:
    f = st.session_state.pop("flash", None)
    if f:
        getattr(st, f[0])(f[1])


# ---------------------------------------------------------------------------
# Stat formatting
# ---------------------------------------------------------------------------
def bat_line(p: Player, year: int, bucket: str = "") -> dict:
    b = p.stats.get(f"{year}{bucket}", {}).get("bat")
    if not b or not b["PA"]:
        return {"G": 0, "AVG": None, "OBP": None, "SLG": None, "HR": 0, "RBI": 0, "R": 0}
    ab = max(1, b["AB"])
    single = b["H"] - b["2B"] - b["3B"] - b["HR"]
    tb = single + 2 * b["2B"] + 3 * b["3B"] + 4 * b["HR"]
    return {"G": b["G"], "AVG": round(b["H"] / ab, 3), "OBP": round((b["H"] + b["BB"]) / b["PA"], 3),
            "SLG": round(tb / ab, 3), "HR": b["HR"], "RBI": b["RBI"], "R": b["R"]}


def pit_line(p: Player, year: int, bucket: str = "") -> dict:
    q = p.stats.get(f"{year}{bucket}", {}).get("pit")
    if not q or not q["BF"]:
        return {"G": 0, "GS": 0, "W": 0, "L": 0, "SV": 0, "IP": "0.0", "ERA": None, "K": 0}
    ip = q["OUTS"] / 3
    return {"G": q["G"], "GS": q["GS"], "W": q["W"], "L": q["L"], "SV": q["SV"],
            "IP": f"{q['OUTS'] // 3}.{q['OUTS'] % 3}", "ERA": round(q["R"] / ip * 9, 2) if ip else None,
            "K": q["K"]}


def player_label(p: Player) -> str:
    pos = p.pos if p.role == "H" else p.role
    lvl = "" if p.level == "MLB" else f" · {p.level}"
    return (f"{p.name} ({pos}, {p.age}) OVR {p.ovr}/POT {p.pot} · {money(p.contract.salary)}"
            f"×{p.contract.years}{lvl}")


def hitters_df(lg: League, ps: list[Player]) -> pd.DataFrame:
    rows = []
    for p in sorted(ps, key=lambda p: -p.ovr):
        r = component_ratings(p)
        rows.append({"Name": p.name, "Pos": p.pos, "Age": p.age, "OVR": p.ovr, "POT": p.pot,
                     "Con": r.get("Contact"), "Pow": r.get("Power"), "Eye": r.get("Eye"),
                     "Spd": r.get("Speed"), "Def": r.get("Defense"),
                     **bat_line(p, lg.year),
                     "Salary": p.contract.salary, "Yrs": p.contract.years,
                     "Contract": p.contract.kind, "Last real season": p.real, "id": p.id})
    return pd.DataFrame(rows)


def pitchers_df(lg: League, ps: list[Player]) -> pd.DataFrame:
    rows = []
    for p in sorted(ps, key=lambda p: (p.role != "SP", -p.ovr)):
        r = component_ratings(p)
        rows.append({"Name": p.name, "Role": p.role, "Age": p.age, "OVR": p.ovr, "POT": p.pot,
                     "Stuff": r.get("Stuff"), "Ctrl": r.get("Control"), "Mov": r.get("Movement"),
                     "Stam": r.get("Stamina"), **pit_line(p, lg.year),
                     "Salary": p.contract.salary, "Yrs": p.contract.years,
                     "Contract": p.contract.kind, "Last real season": p.real, "id": p.id})
    return pd.DataFrame(rows)


RATING_COLS = {c: st.column_config.ProgressColumn(c, min_value=20, max_value=80, format="%d")
               for c in ("OVR", "POT")}
MONEY_COL = {"Salary": st.column_config.NumberColumn("Salary", format="$%.2fM")}


def table(df: pd.DataFrame, height: int | str = "auto") -> None:
    if df.empty:
        st.caption("Nobody here.")
        return
    st.dataframe(df.drop(columns=["id"], errors="ignore"), hide_index=True, width="stretch",
                 height=height, column_config={**RATING_COLS, **MONEY_COL})


def player_card(lg: League, p: Player) -> None:
    team = TEAM_NAMES.get(p.org, "Free agent" if p.level == "FA" else p.org)
    st.markdown(f"### {p.name}")
    st.markdown(f"**{p.pos if p.role == 'H' else p.role}** · age {p.age} · bats {p.bats} / "
                f"throws {p.throws} · {team} ({p.level}) · OVR **{p.ovr}** · POT **{p.pot}**")
    est = " (estimated)" if p.contract.estimated else ""
    st.markdown(f"Contract: {money(p.contract.salary)} × {p.contract.years} yr "
                f"({p.contract.kind}){est} · Service: {p.service:.1f} yrs · "
                f"Last real season: {p.real or 'n/a'}")
    r = component_ratings(p)
    if r:
        st.dataframe(pd.DataFrame([r]), hide_index=True)
    rows_b, rows_p = [], []
    for key in sorted(p.stats):
        yr = int(key[:4])
        bucket = key[4:]
        label = f"{yr}{' (post)' if bucket else ''}"
        if "bat" in p.stats[key]:
            rows_b.append({"Season": label, **bat_line(p, yr, bucket)})
        if "pit" in p.stats[key]:
            rows_p.append({"Season": label, **pit_line(p, yr, bucket)})
    if rows_b:
        st.markdown("**Batting (simulated)**")
        st.dataframe(pd.DataFrame(rows_b), hide_index=True)
    if rows_p:
        st.markdown("**Pitching (simulated)**")
        st.dataframe(pd.DataFrame(rows_p), hide_index=True)


# ---------------------------------------------------------------------------
# Front Office (home)
# ---------------------------------------------------------------------------
def page_front_office() -> None:
    lg = get_lg()
    if lg is None:
        new_career()
        return
    show_flash()
    t = lg.teams[lg.user_team]
    st.title(f"🏟️ {t.name} Front Office")
    phase = {"offseason": f"{lg.year} offseason", "season": f"{lg.year} season · day {lg.day}/162",
             "playoffs": f"{lg.year} postseason"}[lg.phase]
    a, b, c, d = st.columns(4)
    a.metric("Phase", phase)
    a.caption(f"Manager: {t.manager}")
    b.metric("Record", f"{t.wins}-{t.losses}",
             f"{t.runs_for - t.runs_against:+d} run diff" if lg.phase != "offseason" else None)
    pay = lg.payroll(lg.user_team)
    if t.unlimited:
        c.metric("Payroll", money(pay), "💸 Unlimited budget", delta_color="off")
    else:
        c.metric("Payroll", money(pay), f"{money(t.budget - pay)} under budget" if pay <= t.budget
                 else f"{money(pay - t.budget)} OVER budget",
                 delta_color="normal" if pay <= t.budget else "inverse")
    d.metric("Owner confidence", f"{lg.owner.get('confidence', 60)}/100")
    d.caption(f"Goal: {lg.owner.get('goal', '-')}")

    if lg.owner.get("fired"):
        fired_screen(lg)
        return

    st.subheader("What's next")
    controls(lg)

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Your recent games")
        mine = [r for r in lg.results if lg.user_team in (r["away"], r["home"])][:10]
        if mine:
            rows = []
            for r in mine:
                home = r["home"] == lg.user_team
                us, them = (r["home_runs"], r["away_runs"]) if home else (r["away_runs"], r["home_runs"])
                opp = r["away"] if home else r["home"]
                rows.append({"Day": r["day"], "Opponent": ("vs " if home else "@ ") + opp,
                             "Result": f"{'W' if us > them else 'L'} {us}-{them}",
                             "W": r["W"], "L": r["L"], "S": r["S"]})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption("No games yet.")
        if lg.phase != "offseason":
            st.subheader("Division")
            div = season.standings(lg)[f"{t.league} {t.division}"]
            lead = div[0]
            st.dataframe(pd.DataFrame([{
                "Team": x.name, "W": x.wins, "L": x.losses,
                "GB": ((lead.wins - x.wins) + (x.losses - lead.losses)) / 2,
                "RD": x.runs_for - x.runs_against} for x in div]), hide_index=True, width="stretch")
    with right:
        st.subheader("League news")
        for n in lg.news[:14]:
            st.markdown(f"- {n}")
    st.divider()
    save_controls(lg)


def controls(lg: League) -> None:
    me = lg.user_team
    if lg.phase == "offseason":
        if lg.fa_day:
            st.markdown(f"**Free agency, day {lg.fa_day} of {freeagency.FA_DAYS}.** Make offers on "
                        f"the Free Agency page, then advance. Trades are open.")
        else:
            st.markdown("**The free-agency window has closed.** Leftover free agents can still be "
                        "signed cheaply.")
        problems = season.can_start_season(lg)
        c1, c2, c3 = st.columns(3)
        if lg.fa_day and c1.button("⏩ Advance free agency 1 day", width="stretch"):
            freeagency.process_day(lg, season.rng_for(lg, f"fa{lg.fa_day}"))
            st.rerun()
        if problems:
            c2.warning("Fix your roster before Opening Day:\n\n- " + "\n- ".join(problems))
            if c3.button("🛠️ Auto-fix my roster", width="stretch"):
                auto_roster(lg, me)
                flash("Your staff set the best legal 26-man roster.", "success")
                st.rerun()
        elif c2.button(f"⚾ Start the {lg.year} season", type="primary", width="stretch"):
            with st.spinner("Finishing free agency and setting rosters..."):
                season.start_season(lg)
            st.rerun()
    elif lg.phase == "season":
        if season.blocking_event(lg) == "draft":
            st.warning(f"🎓 The draft is underway. "
                       f"{'**You are on the clock!**' if draft.on_clock(lg) == me else ''} "
                       f"Go to the Draft page.")
            return
        problems = roster_problems(lg, me)
        if problems:
            st.warning("Roster issues (your staff will auto-fix if you sim anyway): "
                       + " ".join(problems))
        cols = st.columns(5)
        steps = [("1 day", 1), ("1 week", 7), ("1 month", 30)]
        if lg.day < season.DEADLINE_DAY:
            steps.append(("To trade deadline", season.DEADLINE_DAY - lg.day))
        steps.append(("To end of season", season.SEASON_DAYS - lg.day))
        for col, (label, n) in zip(cols, steps):
            if col.button(f"▶ {label}", width="stretch"):
                with st.spinner(f"Simulating {label.lower()}..."):
                    season.sim_days(lg, n)
                st.rerun()
        st.caption(f"Draft at day {season.DRAFT_DAY} (All-Star break) · trade deadline after day "
                   f"{season.DEADLINE_DAY}. Sims stop automatically for the draft.")
    elif lg.phase == "playoffs":
        po = lg.playoffs
        if po.get("champion"):
            st.success(f"🏆 The {TEAM_NAMES[po['champion']]} won the {lg.year} World Series!")
            if st.button(f"Begin the {lg.year + 1} offseason", type="primary"):
                with st.spinner("Awards, owner review, player development, contracts..."):
                    msgs = offseason.start_offseason(lg)
                flash("\n\n".join(msgs), "info")
                st.rerun()
        else:
            name = season.ROUNDS[po["round"]][0]
            st.markdown(f"**Next round: {name}**")
            st.write(" · ".join(f"{s['hi']} vs {s['lo']}" for s in po["series"]))
            c1, c2 = st.columns(2)
            if c1.button(f"▶ Play the {name}", type="primary", width="stretch"):
                with st.spinner("Playing..."):
                    season.sim_playoff_round(lg)
                st.rerun()
            if c2.button("⏭ Play the rest of the postseason", width="stretch"):
                with st.spinner("Playing..."):
                    while not lg.playoffs.get("champion"):
                        season.sim_playoff_round(lg)
                st.rerun()
        if po.get("done"):
            st.dataframe(pd.DataFrame([{k: d[k] for k in ("round", "winner", "loser", "score")}
                                       for d in po["done"]]), hide_index=True, width="stretch")


def fired_screen(lg: League) -> None:
    st.error("Ownership has fired you. Another club is willing to give you a chance.")
    opts = [a for a in lg.teams if a != lg.user_team]
    new = st.selectbox("Take the job with", opts, format_func=lambda a: TEAM_NAMES[a])
    if st.button("Accept the job", type="primary"):
        old = lg.user_team
        lg.teams[old].gm = GM_BY_TEAM[old].name
        lg.user_team = new
        lg.teams[new].gm = "You"
        lg.owner = {"confidence": 50, "history": lg.owner.get("history", [])}
        season.set_owner_goals(lg)
        lg.log(f"You were hired as GM of the {TEAM_NAMES[new]}.")
        st.rerun()


MODE_LABELS = {"realistic": "Realistic", "custom": "Custom", "unlimited": "Unlimited"}


def money_settings(user: str) -> dict[str, tuple[str, float | None]]:
    """Budget choices for a new career. Returns {team: (mode, amount)}."""
    st.markdown("#### 💰 Money")
    st.caption("Realistic budgets come from each club's market size and how much its owner "
               "spends. Custom budgets stay fixed every season; Unlimited means payroll never "
               "limits you (or them).")
    est = {a: season.team_budget(TEAM_BY_ABBR[a]) for a in TEAM_NAMES}
    mine = st.radio("Your payroll budget", ["Realistic", "Custom", "Unlimited"], horizontal=True,
                    help=f"Realistic for the {TEAM_NAMES[user]} is about ${est[user]:.0f}M "
                         f"(raised to fit the current payroll if needed).")
    my_amt = None
    if mine == "Custom":
        my_amt = st.number_input("Your budget ($M per season)", 20.0, 5000.0,
                                 float(round(est[user], -1)), step=10.0)
    elif mine == "Unlimited":
        st.success("💸 Unlimited money: sign anyone, absorb any contract. Ownership won't "
                   "complain about payroll (they still want wins).")
    others = st.radio("The other 29 teams", ["Realistic", "Same as mine", "Custom per team",
                                             "Unlimited for everyone"], horizontal=True)
    my_mode = mine.lower()
    out: dict[str, tuple[str, float | None]] = {user: (my_mode, my_amt)}
    ai = [a for a in sorted(TEAM_NAMES, key=TEAM_NAMES.get) if a != user]
    if others == "Same as mine":
        amt = my_amt if my_mode == "custom" else est[user]
        for a in ai:
            out[a] = ("unlimited", None) if my_mode == "unlimited" else ("custom", amt)
    elif others == "Unlimited for everyone":
        for a in ai:
            out[a] = ("unlimited", None)
    elif others == "Custom per team":
        df = pd.DataFrame([{"Team": TEAM_NAMES[a], "GM": GM_BY_TEAM[a].name,
                            "Budget ($M)": round(est[a], 1), "Unlimited": False} for a in ai])
        edited = st.data_editor(df, hide_index=True, width="stretch", height=420,
                                disabled=["Team", "GM"], key="ai_budgets",
                                column_config={"Budget ($M)": st.column_config.NumberColumn(
                                    min_value=20.0, max_value=5000.0, step=5.0, format="$%.1fM")})
        for a, (_, row) in zip(ai, edited.iterrows()):
            out[a] = ("unlimited", None) if row["Unlimited"] else ("custom", float(row["Budget ($M)"]))
    return out


def budget_editor(lg: League) -> None:
    """Commissioner tool: change any club's budget mid-career."""
    rows = []
    for a in sorted(lg.teams, key=TEAM_NAMES.get):
        t = lg.teams[a]
        rows.append({"Team": ("⭐ " if a == lg.user_team else "") + t.name, "GM": t.gm,
                     "Mode": MODE_LABELS[t.budget_mode],
                     "Budget ($M)": None if t.unlimited else t.budget,
                     "Payroll ($M)": lg.payroll(a), "abbr": a})
    df = pd.DataFrame(rows)
    edited = st.data_editor(
        df, hide_index=True, width="stretch", height=560, key="budget_editor",
        disabled=["Team", "GM", "Payroll ($M)"], column_order=["Team", "GM", "Mode",
                                                               "Budget ($M)", "Payroll ($M)"],
        column_config={
            "Mode": st.column_config.SelectboxColumn(options=list(MODE_LABELS.values()),
                                                     required=True),
            "Budget ($M)": st.column_config.NumberColumn(min_value=20.0, max_value=5000.0,
                                                         step=5.0, format="$%.1fM"),
            "Payroll ($M)": st.column_config.NumberColumn(format="$%.1fM")})
    st.caption("Pick Custom and type an amount, Realistic to restore the club's normal budget, "
               "or Unlimited.")
    if st.button("Apply budget changes", type="primary"):
        changed = []
        inv = {v: k for k, v in MODE_LABELS.items()}
        for (_, old), (_, new) in zip(df.iterrows(), edited.iterrows()):
            mode = inv[new["Mode"]]
            amt = new["Budget ($M)"]
            if mode == "custom" and (amt is None or pd.isna(amt)):
                amt = lg.teams[new["abbr"]].budget if not lg.teams[new["abbr"]].unlimited else 250.0
            same_amt = (pd.isna(old["Budget ($M)"]) and pd.isna(amt)) or old["Budget ($M)"] == amt
            if mode != inv[old["Mode"]] or (mode == "custom" and not same_amt):
                season.set_budget(lg, new["abbr"], mode, amt)
                changed.append(f"{TEAM_NAMES[new['abbr']]} → {lg.teams[new['abbr']].budget_label()}")
        if changed:
            lg.log("Budget changes: " + "; ".join(changed) + ".")
            flash("Updated: " + "; ".join(changed), "success")
        else:
            flash("No changes to apply.", "info")
        st.rerun()


def new_career() -> None:
    st.title("⚾ Yee GM Sim")
    st.caption(BRAND_NOTE)
    st.markdown(
        "Take over a real MLB club as its general manager: build the roster, make trades with "
        "the league's real GMs, bid in free agency, run the draft and manage the budget, then "
        "simulate every game plate appearance by plate appearance.\n\n"
        "Rosters are **real 40-man rosters, farm systems and free agents** pulled from MLB's "
        "public Stats API (November 2026), with ratings built from each player's 2024-26 "
        "stats. Salaries are estimates (MLB's API has no contract data).")
    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader("Start a new career")
        abbr = st.selectbox("Choose your club", sorted(TEAM_NAMES, key=TEAM_NAMES.get),
                            format_func=lambda a: TEAM_NAMES[a])
        t = TEAM_BY_ABBR[abbr]
        st.markdown(f"You'd replace **{GM_BY_TEAM[abbr].name}** ({GM_BY_TEAM[abbr].title}). "
                    f"Manager: **{MANAGER_BY_TEAM[abbr].name}**. {t.identity}")
        st.caption(f"Market: {t.market} · competitive window: {t.window} · "
                   f"ownership spending {t.owner_spend}/10")
        budgets = money_settings(abbr)
        seed = st.number_input("Random seed", 1, 999999, 2027,
                               help="Same seed and same moves = same results.")
        if st.button("🚀 Start career", type="primary"):
            with st.spinner("Loading 3,000+ real players and building rosters..."):
                st.session_state["lg"] = season.new_league(abbr, int(seed), budgets=budgets)
            st.rerun()
    with c2:
        st.subheader("Load a saved career")
        up = st.file_uploader("Save file (.json.gz)", type=["gz", "json"])
        if up is not None and st.button("📂 Load"):
            try:
                raw = up.getvalue()
                if raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                st.session_state["lg"] = League.from_json(json.loads(raw))
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.error(f"Couldn't read that save file: {e}")


def save_controls(lg: League) -> None:
    st.subheader("💾 Save your career")
    st.caption("Streamlit doesn't keep files between visits. Download a save file and load it "
               "on the Front Office page next time.")
    c1, c2 = st.columns(2)
    if c1.button("Prepare save file"):
        st.session_state["save_blob"] = gzip.compress(json.dumps(lg.to_json()).encode())
    blob = st.session_state.get("save_blob")
    if blob:
        c1.download_button("⬇ Download save", blob,
                           file_name=f"gm_{lg.user_team}_{lg.year}_{lg.phase}.json.gz",
                           mime="application/gzip")
    if c2.button("🗑 Quit this career (unsaved progress is lost)"):
        st.session_state.pop("lg", None)
        st.session_state.pop("save_blob", None)
        st.rerun()


# ---------------------------------------------------------------------------
# Roster
# ---------------------------------------------------------------------------
def page_roster() -> None:
    lg = need_league()
    show_flash()
    me = lg.user_team
    st.title(f"📋 {TEAM_NAMES[me]} Roster")
    mlb = lg.roster(me, "MLB")
    n_p = sum(1 for p in mlb if p.role in ("SP", "RP"))
    st.caption(f"Active roster: {len(mlb)}/26 · pitchers {n_p}/13 max · "
               f"payroll {money(lg.payroll(me))} of {lg.teams[me].budget_label()}")
    for msg in roster_problems(lg, me):
        st.warning(msg)
    tabs = st.tabs(["Active roster", "Triple-A", "Double-A", "Lineup & pitching staff",
                    "Moves", "Player card"])
    with tabs[0]:
        st.markdown("**Position players**")
        table(hitters_df(lg, [p for p in mlb if p.is_hitter]))
        st.markdown("**Pitchers**")
        table(pitchers_df(lg, [p for p in mlb if p.role in ("SP", "RP", "TWP")]))
    for tab, lvl in ((tabs[1], "AAA"), (tabs[2], "AA")):
        with tab:
            ps = lg.roster(me, lvl)
            st.markdown("**Position players**")
            table(hitters_df(lg, [p for p in ps if p.is_hitter]), height=400)
            st.markdown("**Pitchers**")
            table(pitchers_df(lg, [p for p in ps if p.role in ("SP", "RP")]), height=400)
    with tabs[3]:
        depth_editor(lg)
    with tabs[4]:
        moves(lg)
    with tabs[5]:
        org = sorted([p for p in lg.players.values() if p.org == me], key=lambda p: -p.ovr)
        pid = st.selectbox("Player", [p.id for p in org],
                           format_func=lambda i: player_label(lg.players[i]))
        if pid:
            player_card(lg, lg.players[pid])


def depth_editor(lg: League) -> None:
    me = lg.user_team
    t = lg.teams[me]
    validate_depth(lg, me)
    auto = st.toggle("Let my manager set the lineup and pitching staff automatically",
                     value=t.auto_lineup)
    if auto != t.auto_lineup:
        t.auto_lineup = auto
        validate_depth(lg, me)
        st.rerun()
    P = lg.players
    mlb = lg.roster(me, "MLB")
    hitters = sorted([p for p in mlb if p.is_hitter], key=lambda p: -p.ovr)
    arms = sorted([p for p in mlb if p.role in ("SP", "RP", "TWP")], key=lambda p: -p.ovr)
    st.markdown("**Batting order** (top to bottom)")
    with st.form("lineup"):
        new_lineup = []
        for i, (slot, pid) in enumerate(t.lineup):
            c1, c2 = st.columns([1, 4])
            s = c1.selectbox(f"#{i + 1} position", LINEUP_SLOTS,
                             index=LINEUP_SLOTS.index(slot), key=f"slot{i}", disabled=auto)
            ids = [p.id for p in hitters]
            p = c2.selectbox(f"#{i + 1} batter", ids, index=ids.index(pid) if pid in ids else 0,
                             format_func=lambda x: f"{P[x].name} ({P[x].pos}, OVR {P[x].ovr})",
                             key=f"bat{i}", disabled=auto)
            new_lineup.append((s, p))
        st.markdown("**Rotation** (in order) and **closer**")
        arm_ids = [p.id for p in arms]
        rot = []
        cols = st.columns(5)
        for i in range(5):
            cur = t.rotation[i] if i < len(t.rotation) else arm_ids[0]
            rot.append(cols[i].selectbox(f"SP{i + 1}", arm_ids,
                                         index=arm_ids.index(cur) if cur in arm_ids else 0,
                                         format_func=lambda x: f"{P[x].name} ({P[x].ovr})",
                                         key=f"sp{i}", disabled=auto))
        pen_ids = [i for i in arm_ids if i not in rot] or arm_ids
        cur_cl = t.bullpen[0] if t.bullpen and t.bullpen[0] in pen_ids else pen_ids[0]
        closer = st.selectbox("Closer", pen_ids, index=pen_ids.index(cur_cl),
                              format_func=lambda x: f"{P[x].name} ({P[x].role}, OVR {P[x].ovr})",
                              disabled=auto)
        if st.form_submit_button("Save lineup & staff", disabled=auto):
            slots = [s for s, _ in new_lineup]
            players = [p for _, p in new_lineup]
            errs = []
            if sorted(slots) != sorted(LINEUP_SLOTS):
                errs.append("Each position (C, 1B, 2B, 3B, SS, LF, CF, RF, DH) must appear once.")
            if len(set(players)) != 9:
                errs.append("A player can only be in the lineup once.")
            for s, pid in new_lineup:
                if not P[pid].can_play(s):
                    errs.append(f"{P[pid].name} can't play {s} (primary position {P[pid].pos}).")
            if len(set(rot)) != 5:
                errs.append("Pick five different starting pitchers.")
            if errs:
                st.error(" ".join(errs))
            else:
                t.lineup = new_lineup
                t.rotation = rot
                pen = [i for i in arm_ids if i not in rot]
                pen.remove(closer) if closer in pen else None
                t.bullpen = [closer] + sorted(pen, key=lambda i: -P[i].ovr)
                t.auto_lineup = False
                flash("Lineup and pitching staff saved.", "success")
                st.rerun()


def moves(lg: League) -> None:
    me = lg.user_team
    P = lg.players
    mlb = sorted(lg.roster(me, "MLB"), key=lambda p: -p.ovr)
    minors = sorted([p for p in lg.players.values() if p.org == me and p.level in ("AAA", "AA")],
                    key=lambda p: -p.ovr)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Promote to the majors**")
        up = st.multiselect("Minor leaguers", [p.id for p in minors],
                            format_func=lambda i: player_label(P[i]), key="up")
    with c2:
        st.markdown("**Send down to Triple-A**")
        down = st.multiselect("Major leaguers", [p.id for p in mlb],
                              format_func=lambda i: player_label(P[i]), key="down")
    if st.button("Apply roster moves", type="primary", disabled=not (up or down)):
        for i in down:
            P[i].level = "AAA"
        for i in up:
            P[i].level = "MLB"
        validate_depth(lg, me)
        probs = roster_problems(lg, me)
        flash("Moves made." + (" Still to fix: " + " ".join(probs) if probs else
                               " Your roster is legal."), "warning" if probs else "success")
        st.rerun()
    if st.button("🛠️ Let my staff pick the best 26-man roster"):
        auto_roster(lg, me)
        flash("Your staff set the best legal 26-man roster.", "success")
        st.rerun()
    st.divider()
    st.markdown("**Release a player** (guaranteed and arbitration salary stays on your payroll "
                "as dead money)")
    org = mlb + minors
    rel = st.selectbox("Player to release", [None] + [p.id for p in org],
                       format_func=lambda i: "-" if i is None else player_label(P[i]))
    if rel and st.button(f"Release {P[rel].name}", type="secondary"):
        flash(freeagency.release(lg, rel), "success")
        validate_depth(lg, me)
        st.rerun()


# ---------------------------------------------------------------------------
# Trades
# ---------------------------------------------------------------------------
def page_trades() -> None:
    lg = need_league()
    show_flash()
    me = lg.user_team
    st.title("🔁 Trade Center")
    if not season.trades_open(lg):
        st.warning("The trade deadline has passed. Trading reopens after the World Series.")
        return
    P = lg.players
    partners = sorted([a for a in lg.teams if a != me], key=TEAM_NAMES.get)
    other = st.selectbox("Trade partner", partners,
                         format_func=lambda a: f"{TEAM_NAMES[a]} (GM {GM_BY_TEAM[a].name})")
    gm = GM_BY_TEAM[other]
    with st.expander(f"How {gm.name} deals ({gm.archetype})"):
        st.markdown(gm.style)
        st.caption(f"Trade aggressiveness {gm.r('trade_aggression')}/10 · win-now "
                   f"{gm.r('win_now')}/10 · patience with prospects {gm.r('patience')}/10")
    show_minors = st.toggle("Include minor leaguers", value=True)
    levels = ("MLB", "AAA", "AA") if show_minors else ("MLB",)

    def org(abbr):  # noqa: ANN001
        return sorted([p for p in P.values() if p.org == abbr and p.level in levels],
                      key=lambda p: -p.ovr)

    key_get, key_give = f"get_{other}", f"give_{other}"
    # widget values can only be changed before the widgets are drawn
    pending = st.session_state.pop(f"pending_{key_give}", None)
    if pending is not None:
        st.session_state[key_give] = pending
    if st.session_state.pop(f"clear_{other}", False):
        st.session_state[key_get] = []
        st.session_state[key_give] = []
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**You get from the {TEAM_NAMES[other]}**")
        get_ids = st.multiselect("Their players", [p.id for p in org(other)],
                                 format_func=lambda i: player_label(P[i]), key=key_get)
    with c2:
        st.markdown("**You give**")
        give_ids = st.multiselect("Your players", [p.id for p in org(me)],
                                  format_func=lambda i: player_label(P[i]), key=key_give)
    b1, b2 = st.columns(2)
    if b1.button("🤔 What would it take?", disabled=not get_ids, width="stretch"):
        pkg = trades.what_would_it_take(lg, other, get_ids)
        if pkg is None:
            st.session_state["trade_msg"] = ("warning", f"{gm.name}: \"Nothing in your system "
                                             f"gets that done.\"")
        else:
            st.session_state[f"pending_{key_give}"] = pkg
            st.session_state["trade_msg"] = ("info", f"{gm.name} would consider: "
                                             + ", ".join(P[i].name for i in pkg)
                                             + ". (Added to your side. Propose it if you like.)")
        st.rerun()
    if b2.button("📨 Propose trade", type="primary", disabled=not (get_ids or give_ids),
                 width="stretch"):
        ev = trades.propose(lg, other, get_ids, give_ids)
        if ev.accepted:
            st.session_state[f"clear_{other}"] = True
            st.session_state["trade_msg"] = ("success", ev.message + " Trade completed! New "
                                             "players report to Triple-A; set your roster.")
        else:
            st.session_state["trade_msg"] = ("error", ev.message)
            st.session_state["trade_meter"] = ev.value_in / max(1.0, ev.value_in + ev.needed)
        st.rerun()
    m = st.session_state.pop("trade_msg", None)
    if m:
        getattr(st, m[0])(m[1])
    meter = st.session_state.pop("trade_meter", None)
    if meter is not None:
        st.progress(max(0.0, min(1.0, meter)), text=f"Their interest: {meter:.0%} of the way there")
    if get_ids or give_ids:
        st.caption("Value is judged by the AI GM: projected WAR over the contract minus salary, "
                   "weighted by their style (win-now GMs prize this year; patient GMs prize "
                   "prospects).")


# ---------------------------------------------------------------------------
# Free agency & contracts
# ---------------------------------------------------------------------------
def page_free_agency() -> None:
    lg = need_league()
    show_flash()
    me = lg.user_team
    P = lg.players
    st.title("✍️ Free Agency & Contracts")
    t = lg.teams[me]
    if t.unlimited:
        st.caption("💸 Unlimited budget: offer whatever it takes.")
    else:
        room = t.budget - lg.payroll(me)
        st.caption(f"Budget room: {money(room)} (ownership allows going up to 15% over budget, "
                   f"but it hurts their confidence in you).")
    if lg.phase == "offseason" and lg.fa_day:
        st.info(f"Free agency day {lg.fa_day}/{freeagency.FA_DAYS}. Offers are decided as days "
                f"advance; players weigh total guaranteed money (extra years help) and whether "
                f"your team can win. Asking prices drop as the days pass.")
    else:
        st.info("Outside the main bidding window, free agents accept immediately if you meet "
                "their (lower) asking price.")
    tab_fa, tab_mine, tab_ext = st.tabs(["Free agents", "Your offers", "Extensions"])
    with tab_fa:
        c1, c2 = st.columns(2)
        kind = c1.radio("Show", ["Everyone", "Hitters", "Starters", "Relievers"], horizontal=True)
        min_ovr = c2.slider("Minimum OVR", 20, 80, 45)
        fas = [p for p in freeagency.free_agents(lg) if p.ovr >= min_ovr]
        if kind == "Hitters":
            fas = [p for p in fas if p.is_hitter]
        elif kind == "Starters":
            fas = [p for p in fas if p.role == "SP"]
        elif kind == "Relievers":
            fas = [p for p in fas if p.role == "RP"]
        rows = []
        for p in fas[:150]:
            ask, yrs = freeagency.asking(lg, p)
            n_off = len(lg.fa_offers.get(p.id, []))
            rows.append({"Name": p.name, "Pos": p.pos if p.role == "H" else p.role, "Age": p.age,
                         "OVR": p.ovr, "POT": p.pot, "Asking $/yr": ask, "Years": yrs,
                         "Offers": n_off, "Last real season": p.real})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=380,
                     column_config={**RATING_COLS, "Asking $/yr": st.column_config.NumberColumn(
                         format="$%.1fM")})
        if fas:
            pid = st.selectbox("Make an offer to", [p.id for p in fas[:150]],
                               format_func=lambda i: player_label(P[i]))
            ask, yrs = freeagency.asking(lg, P[pid])
            with st.form("offer"):
                c1, c2 = st.columns(2)
                aav = c1.number_input("Salary per year ($M)", 0.78, 80.0, float(ask), step=0.5)
                years = c2.number_input("Years", 1, 10, int(yrs))
                if st.form_submit_button("Submit offer", type="primary"):
                    flash(freeagency.make_offer(lg, me, pid, aav, int(years)))
                    st.rerun()
            with st.expander("Player card"):
                player_card(lg, P[pid])
    with tab_mine:
        mine = [(pid, o) for pid, offers in lg.fa_offers.items() for o in offers
                if o["team"] == me]
        if not mine:
            st.caption("No pending offers.")
        for pid, o in mine:
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{P[pid].name}**: {o['years']} yr / {money(o['aav'])} per year "
                        f"(rival offers: {len(lg.fa_offers[pid]) - 1})")
            if c2.button("Withdraw", key=f"wd{pid}"):
                freeagency.withdraw(lg, me, pid)
                st.rerun()
    with tab_ext:
        cands = sorted([p for p in lg.roster(me, None) if p.contract.kind != "minor"
                        and p.contract.years <= 2], key=lambda p: -p.ovr)
        if not cands:
            st.caption("No players are within two years of free agency.")
        else:
            pid = st.selectbox("Extend", [p.id for p in cands],
                               format_func=lambda i: player_label(P[i]))
            ask, yrs = freeagency.extension_ask(P[pid])
            st.caption(f"His camp is looking for roughly {money(ask)} per year over {yrs} years.")
            with st.form("extend"):
                c1, c2 = st.columns(2)
                aav = c1.number_input("Salary per year ($M)", 0.78, 80.0, float(ask), step=0.5)
                years = c2.number_input("Years", 1, 10, int(yrs))
                if st.form_submit_button("Offer extension", type="primary"):
                    flash(freeagency.extend(lg, pid, aav, int(years)))
                    st.rerun()


# ---------------------------------------------------------------------------
# Draft
# ---------------------------------------------------------------------------
def page_draft() -> None:
    lg = need_league()
    show_flash()
    me = lg.user_team
    P = lg.players
    st.title("🎓 Amateur Draft")
    st.caption("Draft classes are generated (real amateur data isn't available). Scouted "
               "potential includes scouting error, so some picks will bust and some will "
               "become steals. Draftees join Double-A.")
    d = lg.draft
    if not d or (not d.get("active") and not d.get("done")):
        st.info(f"The draft happens at the All-Star break (day {season.DRAFT_DAY}).")
        if d and d.get("pool"):
            st.markdown("**Top prospects in this year's class**")
            draft_board(lg, sorted(d["pool"], key=lambda i: -draft.scouted_pot(P[i]))[:40])
        return
    if d.get("active"):
        clock = draft.on_clock(lg)
        rnd = d["pick"] // 30 + 1
        st.subheader(f"Round {rnd}, pick {d['pick'] + 1}: {TEAM_NAMES.get(clock, '-')} on the clock")
        if clock == me:
            pool = sorted(d["pool"], key=lambda i: -draft.scouted_pot(P[i]))
            pid = st.selectbox("Your pick", pool, format_func=lambda i: (
                f"{P[i].name} ({P[i].pos if P[i].role == 'H' else P[i].role}, {P[i].age}, "
                f"{P[i].real}) scouted POT {draft.scouted_pot(P[i])}"))
            c1, c2 = st.columns(2)
            if c1.button("✅ Draft this player", type="primary"):
                draft.user_pick(lg, pid)
                st.rerun()
            if c2.button("🤖 Auto-draft my remaining picks"):
                draft.advance_to_user(lg, auto_user=True)
                st.rerun()
            draft_board(lg, pool[:60])
    my_picks = [x for x in d.get("picks", []) if x["team"] == me]
    if my_picks:
        st.markdown("**Your picks**")
        st.dataframe(pd.DataFrame(my_picks).drop(columns=["id", "team"]), hide_index=True)
    if d.get("picks"):
        with st.expander("All picks"):
            st.dataframe(pd.DataFrame(d["picks"]).drop(columns=["id"]), hide_index=True,
                         width="stretch")


def draft_board(lg: League, ids: list[int]) -> None:
    P = lg.players
    rows = [{"Name": P[i].name, "Pos": P[i].pos if P[i].role == "H" else P[i].role,
             "Age": P[i].age, "From": P[i].real, "OVR": P[i].ovr,
             "Scouted POT": draft.scouted_pot(P[i])} for i in ids]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=420,
                 column_config={"Scouted POT": st.column_config.ProgressColumn(
                     min_value=20, max_value=80, format="%d"), **RATING_COLS})


# ---------------------------------------------------------------------------
# League
# ---------------------------------------------------------------------------
def page_league() -> None:
    lg = need_league()
    P = lg.players
    st.title(f"📊 {lg.year} League")
    tabs = st.tabs(["Standings", "Leaders", "Player search", "Power rankings", "History"])
    with tabs[0]:
        st_ = season.standings(lg)
        cols = st.columns(2)
        for i, lname in enumerate(("AL", "NL")):
            with cols[i]:
                for div in ("East", "Central", "West"):
                    ts = st_[f"{lname} {div}"]
                    lead = ts[0]
                    st.markdown(f"**{lname} {div}**")
                    st.dataframe(pd.DataFrame([{
                        "Team": ("⭐ " if t.abbr == lg.user_team else "") + t.name,
                        "W": t.wins, "L": t.losses,
                        "Pct": round(t.wins / max(1, t.wins + t.losses), 3),
                        "GB": ((lead.wins - t.wins) + (t.losses - lead.losses)) / 2,
                        "RD": t.runs_for - t.runs_against} for t in ts]),
                        hide_index=True, width="stretch")
    with tabs[1]:
        year = lg.year
        games = max(1, lg.day)
        hitters = [p for p in P.values() if p.org in lg.teams and
                   p.stats.get(str(year), {}).get("bat", {}).get("PA", 0) >= 3.1 * games]
        pitchers = [p for p in P.values() if p.org in lg.teams and
                    p.stats.get(str(year), {}).get("pit", {}).get("OUTS", 0) >= 3 * games]
        relievers = [p for p in P.values() if p.org in lg.teams and
                     p.stats.get(str(year), {}).get("pit", {}).get("SV", 0) > 0]
        if not hitters:
            st.caption("Leaders appear once the season is underway.")
        else:
            def top(ps, fn, n=10, rev=True):  # noqa: ANN001
                return sorted(ps, key=fn, reverse=rev)[:n]
            c1, c2, c3 = st.columns(3)
            for col, title, fn, fmt, ps, rev in (
                    (c1, "AVG", lambda p: bat_line(p, year)["AVG"] or 0, "{:.3f}", hitters, True),
                    (c2, "HR", lambda p: bat_line(p, year)["HR"], "{}", hitters, True),
                    (c3, "RBI", lambda p: bat_line(p, year)["RBI"], "{}", hitters, True),
                    (c1, "ERA", lambda p: pit_line(p, year)["ERA"] or 99, "{:.2f}", pitchers, False),
                    (c2, "Strikeouts", lambda p: pit_line(p, year)["K"], "{}",
                     [p for p in P.values() if p.org in lg.teams and
                      p.stats.get(str(year), {}).get("pit")], True),
                    (c3, "Saves", lambda p: pit_line(p, year)["SV"], "{}", relievers, True)):
                with col:
                    st.markdown(f"**{title}**")
                    st.dataframe(pd.DataFrame([{"Player": p.name, "Team": p.org,
                                                title: fmt.format(fn(p))}
                                               for p in top(ps, fn, rev=rev)]),
                                 hide_index=True, width="stretch")
    with tabs[2]:
        q = st.text_input("Search any player by name")
        if q:
            hits = [p for p in P.values() if q.lower() in p.name.lower()][:30]
            if hits:
                pid = st.selectbox("Results", [p.id for p in hits],
                                   format_func=lambda i: f"{player_label(P[i])} · "
                                                         f"{TEAM_NAMES.get(P[i].org, P[i].org)}")
                player_card(lg, P[pid])
            else:
                st.caption("No match.")
    with tabs[3]:
        rows = sorted(({"Team": TEAM_NAMES[a], "GM": lg.teams[a].gm, "Strength": round(
            team_strength(lg, a), 1), "Payroll": lg.payroll(a), "Budget": lg.teams[a].budget_label(),
            "W": lg.teams[a].wins, "L": lg.teams[a].losses} for a in lg.teams),
            key=lambda r: -r["Strength"])
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=1000,
                     column_config={"Payroll": st.column_config.NumberColumn(format="$%.1fM")})
    with tabs[4]:
        aw = lg.owner.get("awards", {})
        for yr in sorted(aw, reverse=True):
            st.markdown(f"**{yr} awards**")
            for a in aw[yr]:
                st.markdown(f"- {a}")
        hist = lg.teams[lg.user_team].history
        if hist:
            st.markdown("**Your seasons**")
            st.dataframe(pd.DataFrame(hist), hide_index=True)
        champs = [(h["year"], t.name) for t in lg.teams.values() for h in t.history if h["champion"]]
        if champs:
            st.markdown("**Champions**")
            for y, n in sorted(champs, reverse=True):
                st.markdown(f"- {y}: {n}")


# ---------------------------------------------------------------------------
# Finances & news
# ---------------------------------------------------------------------------
def page_finances() -> None:
    lg = need_league()
    me = lg.user_team
    t = lg.teams[me]
    st.title("💰 Finances")
    pay = lg.payroll(me)
    a, b, c = st.columns(3)
    a.metric("Payroll", money(pay))
    b.metric("Budget", t.budget_label(), MODE_LABELS[t.budget_mode], delta_color="off")
    if t.unlimited:
        c.metric("Room", "∞")
        st.success("💸 Unlimited money. Payroll never limits your moves or upsets ownership.")
    else:
        c.metric("Room", money(t.budget - pay))
        st.progress(min(1.0, pay / t.budget), text=f"{pay / t.budget:.0%} of budget used")
    st.markdown(f"**Owner's goal for {lg.year}:** {lg.owner.get('goal', '-')} · confidence "
                f"{lg.owner.get('confidence', 60)}/100. Finishing over budget or missing the goal "
                f"lowers confidence; at 10 or below, you're fired.")
    rows = [{"Player": p.name, "Pos": p.pos if p.role == "H" else p.role, "Level": p.level,
             "Salary": p.contract.salary, "Years left": p.contract.years,
             "Total owed": round(p.contract.total, 1), "Type": p.contract.kind,
             "Estimated": "yes" if p.contract.estimated else "",
             "Projected value ($M/yr)": market_value(p)[0]}
            for p in lg.roster(me, None) if p.contract.kind != "minor"]
    df = pd.DataFrame(rows).sort_values("Salary", ascending=False) if rows else pd.DataFrame()
    st.dataframe(df, hide_index=True, width="stretch", height=500,
                 column_config={k: st.column_config.NumberColumn(format="$%.2fM")
                                for k in ("Salary", "Total owed", "Projected value ($M/yr)")})
    if t.dead_money:
        st.markdown("**Dead money** (released players still being paid)")
        st.dataframe(pd.DataFrame(t.dead_money), hide_index=True)
    hist = lg.owner.get("history", [])
    if hist:
        st.markdown("**Owner reviews**")
        st.dataframe(pd.DataFrame(hist), hide_index=True, width="stretch")
    with st.expander("🛠️ Commissioner: set any team's budget (including unlimited)"):
        budget_editor(lg)


def page_news() -> None:
    lg = need_league()
    st.title("📰 League News")
    q = st.text_input("Filter (team or player name)")
    items = [n for n in lg.news if not q or q.lower() in n.lower()]
    for n in items[:300]:
        st.markdown(f"- {n}")
