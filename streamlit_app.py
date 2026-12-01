"""Streamlit web app for Yee GM Sim.

Run locally:  streamlit run streamlit_app.py
"""
from __future__ import annotations

import random

import altair as alt
import pandas as pd
import streamlit as st

from mlb_gm_sim.fit import WEIGHTS, evaluate, optimal_assignment, rank_gms_for, rank_teams_for
from gm_game import ui as gm_ui
from gm_game.branding import top_bar
from mlb_gm_sim.gms import ALL_GMS, FORMER_GMS, GM_BY_TEAM, GMS
from mlb_gm_sim.manager_fit import evaluate_manager, rank_managers_for, rank_teams_for_manager
from mlb_gm_sim.managers import ALL_MANAGERS, FORMER_MANAGERS, MANAGER_BY_TEAM, MANAGERS
from mlb_gm_sim.models import (GM, GM_ATTRS, MANAGER_ATTRS, PLAYSTYLE_ATTRS, FitResult,
                               ManagerFit)
from mlb_gm_sim.simulate import League, monte_carlo
from mlb_gm_sim.teams import TEAM_BY_ABBR, TEAMS

st.set_page_config(page_title="Yee GM Sim", page_icon="⚾", layout="wide")

GM_BY_NAME = {g.name: g for g in ALL_GMS}
_by_last = lambda n: n.split()[-1]  # noqa: E731
GM_NAMES = sorted((g.name for g in GMS), key=_by_last)                # current GMs only
ALL_GM_NAMES = GM_NAMES + sorted((g.name for g in FORMER_GMS), key=_by_last)


def gm_label(name: str) -> str:
    g = GM_BY_NAME[name]
    if g.is_former:
        return f"{name} (former, ex-{g.team})"
    if g.status == "interim":
        return f"{name} (interim, {g.team})"
    return f"{name} ({g.team})"


def status_line(g: GM) -> str:
    if g.is_former:
        return f"**Former {g.title}, {TEAM_BY_ABBR[g.team].name}** ({g.since}-2026)"
    tag = "Interim " if g.status == "interim" else ""
    return f"**{tag}{g.title}, {TEAM_BY_ABBR[g.team].name}** · since {g.since}"
TEAM_LABELS = {f"{t.name} ({t.abbr})": t.abbr for t in sorted(TEAMS, key=lambda t: t.name)}
COMPONENT_LABELS = {
    "window": "Competitive window", "resources": "Budget & spending", "needs": "Team needs",
    "farm": "Farm system", "analytics": "Analytics / R&D", "playstyle": "Roster weak spots",
    "market": "Market pressure",
}


# ---------------------------------------------------------------------------
# Cached computations
# ---------------------------------------------------------------------------
@st.cache_data
def fit_matrix_df() -> pd.DataFrame:
    rows = [{"GM": g.name, "Team": t.abbr, "Fit": round(evaluate(g, t).score, 1),
             "Current": g.runs(t.abbr)} for g in GMS for t in TEAMS]
    return pd.DataFrame(rows)


@st.cache_data
def optimal() -> dict[str, str]:
    return optimal_assignment(GMS, TEAMS)


@st.cache_data(show_spinner="Running simulations...")
def run_compare(seasons: int, runs: int, seed: int):
    cur = dict(GM_BY_TEAM)
    opt = {a: GM_BY_NAME[n] for a, n in optimal().items()}
    return (monte_carlo(TEAMS, cur, seasons, runs, seed),
            monte_carlo(TEAMS, opt, seasons, runs, seed))


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------
def ratings_chart(values: dict[str, int], labels: dict[str, str], color: str = "#3b82c4"):
    df = pd.DataFrame({"Attribute": [labels[k] for k in values], "Rating": list(values.values())})
    chart = (alt.Chart(df).mark_bar(color=color, cornerRadiusEnd=3)
             .encode(x=alt.X("Rating:Q", scale=alt.Scale(domain=[0, 10])),
                     y=alt.Y("Attribute:N", sort=None, title=None,
                             axis=alt.Axis(labelLimit=260, labelOverlap=False)),
                     tooltip=["Attribute", "Rating"])
             .properties(height=32 * len(df)))
    text = chart.mark_text(align="left", dx=4, color="gray").encode(text="Rating:Q")
    st.altair_chart(chart + text, width="stretch")


def show_fit(res: FitResult, components: bool = False) -> None:
    current = (" · current GM" if res.gm.runs(res.team.abbr)
               else " · former GM here" if res.gm.is_former and res.gm.team == res.team.abbr
               else "")
    c1, c2 = st.columns([1, 3])
    c1.metric("Fit score", f"{res.score:.1f}", help="0-100 weighted fit")
    c1.markdown(f"**Grade: {res.grade}**{current}")
    with c2:
        p, n = st.columns(2)
        with p:
            st.markdown("**Pros**")
            for x in res.pros or ["No standout strengths for this club."]:
                st.markdown(f":green[✔] {x}")
        with n:
            st.markdown("**Cons**")
            for x in res.cons or ["No major red flags."]:
                st.markdown(f":red[✘] {x}")
    if components:
        df = pd.DataFrame({
            "Component": [COMPONENT_LABELS[k] for k in res.components],
            "Score (-1 to +1)": [round(v, 2) for v in res.components.values()],
            "Weight": [f"{WEIGHTS[k]:.0%}" for k in res.components],
        })
        chart = (alt.Chart(df).mark_bar()
                 .encode(x=alt.X("Score (-1 to +1):Q", scale=alt.Scale(domain=[-1, 1])),
                         y=alt.Y("Component:N", sort=None, title=None),
                         color=alt.condition(alt.datum["Score (-1 to +1)"] >= 0,
                                             alt.value("#2e8b57"), alt.value("#c0392b")),
                         tooltip=list(df.columns))
                 .properties(height=240))
        st.altair_chart(chart, width="stretch")


def fit_table(results: list[FitResult], key: str, current_col: str) -> None:
    df = pd.DataFrame([{
        "Rank": i, key: (r.team.name if key == "Team" else gm_label(r.gm.name)),
        "Fit": round(r.score, 1), "Grade": r.grade,
        current_col: ("⭐" if r.gm.runs(r.team.abbr)
                      else "former" if r.gm.is_former and r.gm.team == r.team.abbr else ""),
    } for i, r in enumerate(results, 1)])
    st.dataframe(df, hide_index=True, width="stretch", height=420,
                 column_config={"Fit": st.column_config.ProgressColumn(
                     "Fit", min_value=0, max_value=100, format="%.1f")})


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
MGR_BY_NAME = {m.name: m for m in ALL_MANAGERS}
ALL_MGR_NAMES = (sorted((m.name for m in MANAGERS), key=_by_last)
                 + sorted((m.name for m in FORMER_MANAGERS), key=_by_last))
MGR_TAGS = {"incoming": "new for 2027", "outgoing": "not returning", "former": "former"}


def mgr_label(name: str) -> str:
    m = MGR_BY_NAME[name]
    tag = MGR_TAGS.get(m.status)
    where = f"ex-{m.team}" if m.is_former else m.team
    return f"{name} ({where}{', ' + tag if tag and not m.is_former else ''})"


def show_manager_fit(f: ManagerFit) -> None:
    here = (" · current manager" if f.manager.runs(f.team.abbr)
            else " · former manager here" if f.manager.team == f.team.abbr else "")
    c1, c2 = st.columns([1, 3])
    c1.metric("Manager fit", f"{f.score:.1f}", help="60% fit with the team, 40% fit with its GM")
    c1.markdown(f"**Grade: {f.grade}**{here}")
    c1.caption(f"Team fit {f.team_score:+.2f} · GM fit {f.gm_score:+.2f} (scale -1 to +1)")
    with c2:
        p, n = st.columns(2)
        with p:
            st.markdown("**Pros**")
            for x in f.pros or ["No standout strengths here."]:
                st.markdown(f":green[✔] {x}")
        with n:
            st.markdown("**Cons**")
            for x in f.cons or ["No major red flags."]:
                st.markdown(f":red[✘] {x}")


def manager_table(fits: list[ManagerFit], by_team: bool) -> None:
    df = pd.DataFrame([{
        "Rank": i,
        ("Team" if by_team else "Manager"): (f.team.name if by_team else mgr_label(f.manager.name)),
        "GM": f.gm.name, "Fit": round(f.score, 1), "Grade": f.grade,
        "Here now": "⭐" if f.manager.runs(f.team.abbr) else "",
    } for i, f in enumerate(fits, 1)])
    if not by_team:
        df = df.drop(columns="GM")
    st.dataframe(df, hide_index=True, width="stretch", height=420,
                 column_config={"Fit": st.column_config.ProgressColumn(
                     "Fit", min_value=0, max_value=100, format="%.1f")})


def page_home() -> None:
    st.title("⚾ Yee GM Sim: Scouting Reports")
    st.markdown(
        "Every MLB baseball-operations leader, every dugout manager, every club, and "
        "how well each one would fit everywhere else. Explore GM, manager and team "
        "styles, see the pros and cons of each match, and simulate seasons where each "
        "GM and manager run their club their own way.")
    df = fit_matrix_df()
    cur = df[df["Current"]]
    a, b, c, d = st.columns(4)
    a.metric("GMs / Managers", f"{len(GMS)} / {len(MANAGERS)}")
    b.metric("Teams", len(TEAMS))
    best = cur.loc[cur["Fit"].idxmax()]
    worst = cur.loc[cur["Fit"].idxmin()]
    c.metric("Best current fit", best["GM"].split()[-1], f"{best['Fit']} with {best['Team']}")
    d.metric("Worst current fit", worst["GM"].split()[-1], f"{worst['Fit']} with {worst['Team']}",
             delta_color="inverse")

    st.subheader("Every GM's fit with their own team")
    rows = []
    for g in GMS:
        ranked = rank_teams_for(g, TEAMS)
        cur_rank = next(i for i, r in enumerate(ranked, 1) if r.team.abbr == g.team)
        rows.append({"GM": g.name, "Team": g.team, "Archetype": g.archetype,
                     "Fit with own team": round(ranked[cur_rank - 1].score, 1),
                     "Own team rank (of 30)": cur_rank,
                     "Best fit": ranked[0].team.name, "Best fit score": round(ranked[0].score, 1)})
    st.dataframe(pd.DataFrame(rows).sort_values("Fit with own team", ascending=False),
                 hide_index=True, width="stretch", height=600,
                 column_config={"Fit with own team": st.column_config.ProgressColumn(
                     min_value=0, max_value=100, format="%.1f")})
    st.subheader("Every dugout: GM + manager pairings")
    duo = []
    for t in TEAMS:
        g, m = GM_BY_TEAM[t.abbr], MANAGER_BY_TEAM[t.abbr]
        f = evaluate_manager(m, t, g)
        duo.append({"Team": t.name, "GM": g.name, "Manager": m.name,
                    "Manager status": MGR_TAGS.get(m.status, ""),
                    "Manager archetype": m.archetype, "Manager fit": round(f.score, 1)})
    st.dataframe(pd.DataFrame(duo).sort_values("Manager fit", ascending=False),
                 hide_index=True, width="stretch", height=600,
                 column_config={"Manager fit": st.column_config.ProgressColumn(
                     min_value=0, max_value=100, format="%.1f")})

    st.subheader("Dugout changes during 2026")
    st.dataframe(pd.DataFrame([{
        "Team": TEAM_BY_ABBR[m.team].name, "Former manager": m.name,
        "What happened": m.status_note,
        "Manager now": mgr_label(MANAGER_BY_TEAM[m.team].name)} for m in FORMER_MANAGERS]
        + [{"Team": TEAM_BY_ABBR[m.team].name, "Former manager": m.name,
            "What happened": m.status_note, "Manager now": "Search underway"}
           for m in MANAGERS if m.status == "outgoing"]),
        hide_index=True, width="stretch")

    st.subheader("Front-office changes during 2026")
    st.markdown("These executives left their clubs during 2026. They're still in the app "
                "as candidates, so you can see where they'd fit next.")
    st.dataframe(pd.DataFrame([{
        "Team": TEAM_BY_ABBR[g.team].name, "Former GM": g.name, "What happened": g.status_note,
        "Now running the club": gm_label(GM_BY_TEAM[g.team].name)} for g in FORMER_GMS]),
        hide_index=True, width="stretch")
    st.caption("Front offices verified against MLB.com and major outlets in November 2026. "
               "All ratings are subjective estimates from public track records.")


def page_gm() -> None:
    st.title("GM Profiles")
    name = st.selectbox("Choose a GM (former GMs are listed last)", ALL_GM_NAMES,
                        index=ALL_GM_NAMES.index("Andrew Friedman"), format_func=gm_label)
    g = GM_BY_NAME[name]
    st.header(g.name)
    st.markdown(f"{status_line(g)} · Archetype: **{g.archetype}**")
    if g.status_note:
        (st.warning if g.is_former else st.info)(g.status_note)

    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**Background:** {g.background}")
        st.markdown(f"**How they run a team:** {g.style}")
        st.markdown("**Signature moves**")
        for m in g.signature_moves:
            st.markdown(f"- {m}")
    with right:
        st.markdown("**Style ratings**")
        ratings_chart(g.ratings, GM_ATTRS)

    st.subheader(f"Where {g.name} fits across MLB")
    ranked = rank_teams_for(g, TEAMS)
    c1, c2 = st.columns([2, 3])
    with c1:
        fit_table(ranked, "Team", "Current")
    with c2:
        pick = st.selectbox("See pros and cons for a team",
                            [r.team.name for r in ranked],
                            key="gm_team_pick")
        show_fit(next(r for r in ranked if r.team.name == pick), components=True)

    with st.expander("Top 3 fits"):
        for r in ranked[:3]:
            st.markdown(f"#### {r.team.name}")
            show_fit(r)
    with st.expander("Worst 3 fits"):
        for r in ranked[-3:]:
            st.markdown(f"#### {r.team.name}")
            show_fit(r)


def page_team() -> None:
    st.title("Team Profiles")
    labels = list(TEAM_LABELS)
    label = st.selectbox("Choose a team", labels)
    t = TEAM_BY_ABBR[TEAM_LABELS[label]]
    st.header(t.name)
    st.markdown(f"**{t.full_division}** · {t.market}-market · window: **{t.window.upper()}** · "
                f"GM: **{GM_BY_TEAM[t.abbr].name}** · manager: "
                f"**{mgr_label(MANAGER_BY_TEAM[t.abbr].name)}**")
    st.markdown(f"**Playstyle:** {t.identity}")
    if t.notes:
        st.markdown(f"**Note:** {t.notes}")
    st.markdown("**Biggest needs in a GM:** " + ", ".join(GM_ATTRS[n] for n in t.needs))

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Organization**")
        ratings_chart({"payroll": t.payroll_capacity, "owner": t.owner_spend,
                       "roster": t.roster, "farm": t.farm, "infra": t.analytics_infra},
                      {"payroll": "Payroll capacity", "owner": "Ownership spending",
                       "roster": "MLB roster talent", "farm": "Farm system",
                       "infra": "Analytics infrastructure"}, color="#c8505f")
    with c2:
        st.markdown("**Playstyle**")
        ratings_chart(t.playstyle, PLAYSTYLE_ATTRS, color="#3f9152")

    st.subheader(f"Which GMs fit the {t.name}")
    ranked = rank_gms_for(t, ALL_GMS)
    st.caption("Includes the four executives who left their clubs during 2026, marked as former.")
    c1, c2 = st.columns([2, 3])
    with c1:
        fit_table(ranked, "GM", "Current GM")
    with c2:
        pick = st.selectbox("See pros and cons for a GM", [r.gm.name for r in ranked],
                            format_func=gm_label, key="team_gm_pick")
        show_fit(next(r for r in ranked if r.gm.name == pick), components=True)

    g, m = GM_BY_TEAM[t.abbr], MANAGER_BY_TEAM[t.abbr]
    st.subheader(f"The dugout: {m.name} with GM {g.name}")
    if m.status_note:
        st.info(m.status_note)
    show_manager_fit(evaluate_manager(m, t, g))

    st.subheader(f"Which managers fit the {t.name} (working with {g.name})")
    fits = rank_managers_for(t, g, ALL_MANAGERS)
    c1, c2 = st.columns([2, 3])
    with c1:
        manager_table(fits, by_team=False)
    with c2:
        mp = st.selectbox("See pros and cons for a manager", [f.manager.name for f in fits],
                          format_func=mgr_label, key="team_mgr_pick")
        show_manager_fit(next(f for f in fits if f.manager.name == mp))


def page_managers() -> None:
    st.title("Field Managers")
    st.markdown("The person in the dugout. Each manager's fit blends how well they suit "
                "the **team** (window, market, roster, young talent) with how well they "
                "align with that team's **GM** (data, patience, urgency).")
    name = st.selectbox("Choose a manager (former managers are listed last)", ALL_MGR_NAMES,
                        index=ALL_MGR_NAMES.index("Dave Roberts"), format_func=mgr_label)
    m = MGR_BY_NAME[name]
    team = TEAM_BY_ABBR[m.team].name
    st.header(m.name)
    role = f"Former manager, {team}" if m.is_former else f"Manager, {team}"
    st.markdown(f"**{role}** · since {m.since} · Archetype: **{m.archetype}**")
    if m.status_note:
        (st.warning if m.is_former else st.info)(m.status_note)

    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**Background:** {m.background}")
        st.markdown(f"**Dugout style:** {m.style}")
        st.markdown("**Highlights**")
        for h in m.highlights:
            st.markdown(f"- {h}")
    with right:
        st.markdown("**Ratings**")
        ratings_chart(m.ratings, MANAGER_ATTRS, color="#9b6bc4")

    st.subheader(f"Where {m.name} fits (each team with its current GM)")
    ranked = rank_teams_for_manager(m, TEAMS, GM_BY_TEAM)
    c1, c2 = st.columns([2, 3])
    with c1:
        manager_table(ranked, by_team=True)
    with c2:
        pick = st.selectbox("See pros and cons for a team", [f.team.name for f in ranked],
                            key="mgr_team_pick")
        show_manager_fit(next(f for f in ranked if f.team.name == pick))


def page_fit() -> None:
    st.title("Fit Lab")
    st.markdown("Pick any GM and any team to see the full breakdown.")
    c1, c2 = st.columns(2)
    name = c1.selectbox("GM", ALL_GM_NAMES, format_func=gm_label)
    label = c2.selectbox("Team", list(TEAM_LABELS))
    res = evaluate(GM_BY_NAME[name], TEAM_BY_ABBR[TEAM_LABELS[label]])
    st.subheader(f"{res.gm.name} → {res.team.name}")
    show_fit(res, components=True)

    st.markdown("**Side by side: GM style vs. what the team needs**")
    rows = [{"Need": GM_ATTRS[n], "GM rating": res.gm.r(n)} for n in res.team.needs]
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def page_matrix() -> None:
    st.title("Fit Matrix")
    st.markdown("Every GM against every team. Darker = better fit. Outlined cells "
                "are each GM's current club.")
    df = fit_matrix_df()
    order = [g.name for g in GMS]
    teams = [t.abbr for t in TEAMS]
    base = alt.Chart(df).encode(
        x=alt.X("Team:N", sort=teams, axis=alt.Axis(orient="top", labelAngle=0)),
        y=alt.Y("GM:N", sort=order, title=None),
        tooltip=["GM", "Team", "Fit"])
    heat = base.mark_rect().encode(
        color=alt.Color("Fit:Q", scale=alt.Scale(scheme="blues", domain=[20, 100])))
    outline = base.transform_filter(alt.datum.Current).mark_rect(
        fill=None, stroke="#e67e22", strokeWidth=2.5)
    st.altair_chart((heat + outline).properties(height=750), width="stretch")
    wide = df.pivot(index="GM", columns="Team", values="Fit").loc[order, teams]
    st.download_button("Download matrix as CSV", wide.to_csv().encode(), "gm_fit_matrix.csv",
                       "text/csv")


def page_assign() -> None:
    st.title("Optimal League-Wide Assignment")
    st.markdown("If every club could hire any GM, which assignment maximizes total fit "
                "across the league? (Solved exactly with the Hungarian algorithm; the "
                "incumbent bonus is turned off so it's a fair comparison.)")
    best = optimal()
    rows = []
    for t in TEAMS:
        cur, opt = GM_BY_TEAM[t.abbr], GM_BY_NAME[best[t.abbr]]
        fc = evaluate(cur, t, incumbent_bonus=False).score
        fo = evaluate(opt, t, incumbent_bonus=False).score
        rows.append({"Team": t.name, "Current GM": cur.name, "Current fit": round(fc, 1),
                     "Optimal GM": opt.name, "Optimal fit": round(fo, 1),
                     "Change": round(fo - fc, 1), "Moves": cur is not opt})
    df = pd.DataFrame(rows)
    a, b, c = st.columns(3)
    a.metric("Average fit today", f"{df['Current fit'].mean():.1f}")
    b.metric("Average fit, optimal", f"{df['Optimal fit'].mean():.1f}",
             f"{df['Optimal fit'].mean() - df['Current fit'].mean():+.1f}")
    c.metric("GMs who would change teams", int(df["Moves"].sum()))
    st.dataframe(df.drop(columns="Moves"), hide_index=True, width="stretch",
                 height=1090)


def build_assignment(mode: str, swaps: list[tuple[str, str]], seed: int) -> dict:
    if mode == "Optimal":
        assign = {a: GM_BY_NAME[n] for a, n in optimal().items()}
    elif mode == "Random":
        shuffled = GMS[:]
        random.Random(seed).shuffle(shuffled)
        assign = {t.abbr: g for t, g in zip(TEAMS, shuffled)}
    else:
        assign = dict(GM_BY_TEAM)
    for name, abbr in swaps:
        g = GM_BY_NAME[name]
        old = next(a for a, x in assign.items() if x is g)
        displaced = assign[abbr]
        assign[abbr], assign[old] = g, displaced
    return assign


def page_simulate() -> None:
    st.title("Season Simulator")
    st.markdown(
        "Each offseason players age, prospects graduate, and every GM decides to "
        "**buy**, **sell** or **hold** based on their style and their club's budget. "
        "Managers add a small in-season edge (worth up to ~3 wins) that grows in "
        "October. Then a 162-game season and the 12-team postseason are played.")
    c1, c2, c3 = st.columns(3)
    seasons = c1.slider("Seasons", 1, 15, 5)
    mode = c2.radio("GM assignment", ["Current", "Optimal", "Random"], horizontal=True)
    seed = c3.number_input("Random seed", 0, 99999, 2026,
                           help="Same seed = same results. Change it for a new run.")

    st.markdown("**Optional: move GMs to new teams** (the displaced GM takes their old job)")
    if "swaps" not in st.session_state:
        st.session_state.swaps = []
    s1, s2, s3 = st.columns([2, 2, 1])
    sg = s1.selectbox("GM", GM_NAMES, key="swap_gm")
    stm = s2.selectbox("Goes to", list(TEAM_LABELS), key="swap_team")
    if s3.button("Add move", width="stretch"):
        st.session_state.swaps.append((sg, TEAM_LABELS[stm]))
    if st.session_state.swaps:
        st.markdown(" · ".join(f"**{g}** → {a}" for g, a in st.session_state.swaps))
        if st.button("Clear moves"):
            st.session_state.swaps = []
            st.rerun()

    if not st.button("▶ Run simulation", type="primary"):
        return

    assign = build_assignment(mode, st.session_state.swaps, int(seed))
    league = League(TEAMS, assign, seed=int(seed))
    results = league.run(seasons)

    st.subheader("Champions")
    champs = pd.DataFrame([{
        "Season": s.year,
        "Champion": league.franchises[s.champion].team.name,
        "GM": league.franchises[s.champion].gm.name,
        "Runner-up": league.franchises[s.runner_up].team.name,
        "Series": next(sc for (rnd, _w, _l, sc) in s.rounds if rnd == "World Series"),
    } for s in results])
    st.dataframe(champs, hide_index=True, width="stretch")

    st.subheader("GM & manager leaderboard")
    lb = pd.DataFrame(league.gm_summary()).rename(columns={
        "gm": "GM", "manager": "Manager", "team": "Team", "fit": "GM fit",
        "mgr_fit": "Manager fit", "avg_wins": "Avg wins",
        "playoffs": "Playoffs", "pennants": "Pennants", "titles": "Titles",
        "end_talent": "End talent", "end_farm": "End farm"})
    lb["Avg wins"] = lb["Avg wins"].round(1)
    st.dataframe(lb, hide_index=True, width="stretch", height=600)

    st.subheader("Wins by season")
    hist = pd.DataFrame([{"Season": h["year"], "Team": f.abbr, "Wins": h["wins"],
                          "GM": f.gm.name}
                         for f in league.franchises.values() for h in f.history])
    pick = st.multiselect("Teams to chart", [t.abbr for t in TEAMS],
                          default=list(dict.fromkeys([results[-1].champion, "LAD", "NYY"])))
    if pick:
        st.altair_chart(
            alt.Chart(hist[hist["Team"].isin(pick)]).mark_line(point=True)
            .encode(x="Season:O", y=alt.Y("Wins:Q", scale=alt.Scale(domain=[40, 120])),
                    color="Team:N", tooltip=["Team", "GM", "Season", "Wins"]),
            width="stretch")

    st.subheader("Season by season")
    for s in results:
        with st.expander(f"{s.year}: {league.franchises[s.champion].team.name} win the World Series"):
            cols = st.columns(2)
            for i, lg in enumerate(("AL", "NL")):
                with cols[i]:
                    for div in ("East", "Central", "West"):
                        rows = s.standings[f"{lg} {div}"]
                        st.markdown(f"**{lg} {div}**")
                        st.dataframe(pd.DataFrame(
                            [{"Team": a, "W": w, "L": 162 - w,
                              "GM": league.franchises[a].gm.name} for a, w in rows]),
                            hide_index=True, width="stretch")
            st.markdown("**Postseason**")
            for rnd, w, l, sc in s.rounds:
                st.markdown(f"- {rnd}: **{w}** def. {l} ({sc})")
            st.markdown("**Offseason moves**")
            st.dataframe(pd.DataFrame(
                [{"Team": a, "GM": league.franchises[a].gm.name, "Move": m}
                 for a, ms in s.moves.items() for m in ms]),
                hide_index=True, width="stretch")


def page_compare() -> None:
    st.title("Current vs. Optimal GMs")
    st.markdown("Runs the simulation many times with today's GMs and with the optimal "
                "assignment, then compares average results for every team.")
    c1, c2 = st.columns(2)
    seasons = c1.slider("Seasons per run", 1, 10, 5)
    runs = c2.slider("Number of runs", 10, 200, 50, step=10)
    if not st.button("▶ Run comparison", type="primary"):
        return
    a, b = run_compare(seasons, runs, 0)
    opt = optimal()
    df = pd.DataFrame([{
        "Team": t.abbr, "Current GM": GM_BY_TEAM[t.abbr].name,
        "Current wins": round(a[t.abbr]["wins"], 1),
        "Current title %": round(100 * a[t.abbr]["title_rate"], 1),
        "Optimal GM": opt[t.abbr],
        "Optimal wins": round(b[t.abbr]["wins"], 1),
        "Optimal title %": round(100 * b[t.abbr]["title_rate"], 1),
        "Win change": round(b[t.abbr]["wins"] - a[t.abbr]["wins"], 1),
    } for t in TEAMS]).sort_values("Win change", ascending=False)
    st.altair_chart(
        alt.Chart(df).mark_bar().encode(
            x=alt.X("Win change:Q", title="Avg wins gained with optimal GM"),
            y=alt.Y("Team:N", sort="-x", title=None),
            color=alt.condition(alt.datum["Win change"] >= 0,
                                alt.value("#2e8b57"), alt.value("#c0392b")),
            tooltip=list(df.columns)).properties(height=650),
        width="stretch")
    st.dataframe(df, hide_index=True, width="stretch", height=600)


def _page(fn, title: str, icon: str, default: bool = False):  # noqa: ANN001
    return st.Page(fn, title=title, icon=icon, url_path=fn.__name__, default=default)


nav = st.navigation({
    "GM Career": [
        _page(gm_ui.page_front_office, "Front Office", "🏟️", default=True),
        _page(gm_ui.page_roster, "Roster", "📋"),
        _page(gm_ui.page_trades, "Trade Center", "🔁"),
        _page(gm_ui.page_free_agency, "Free Agency", "✍️"),
        _page(gm_ui.page_draft, "Draft", "🎓"),
        _page(gm_ui.page_league, "League", "📊"),
        _page(gm_ui.page_finances, "Finances", "💰"),
        _page(gm_ui.page_news, "News", "📰"),
    ],
    "Scouting Reports": [
        _page(page_home, "Overview", "🏠"),
        _page(page_gm, "GM Profiles", "👔"),
        _page(page_managers, "Managers", "🧢"),
        _page(page_team, "Team Profiles", "🏟️"),
        _page(page_fit, "Fit Lab", "🔬"),
        _page(page_matrix, "Fit Matrix", "🗺️"),
        _page(page_assign, "Optimal Assignment", "🔀"),
        _page(page_simulate, "Season Simulator", "📅"),
        _page(page_compare, "Current vs. Optimal", "📈"),
    ],
})

top_bar()

with st.sidebar:
    lg_now = gm_ui.get_lg()
    if lg_now is not None:
        t_now = lg_now.teams[lg_now.user_team]
        st.markdown(f"**{t_now.name}** · {lg_now.year} {lg_now.phase}")
        st.caption(f"{t_now.wins}-{t_now.losses} · payroll ${lg_now.payroll(lg_now.user_team):.0f}M")
    st.caption("Rosters from MLB's public Stats API (Nov. 2026). Ratings, salaries and the "
               "GM/manager analysis are estimates.")
    st.caption(gm_ui.BRAND_NOTE)
    st.caption("Light or dark mode: open the ⋮ menu at the top right.")

nav.run()
