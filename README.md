# Yee GM Sim

A [Yee Studios](https://yee-platform.vercel.app/) product. Not affiliated with or
endorsed by Major League Baseball, its clubs or the MLB Players Association.

Two things in one Streamlit app:

1. **GM Career** (the game): take over a real MLB club and run it: trades with AI
   versions of the league's real GMs, free agency, contracts, the draft, the
   26-man roster, lineups and the budget, then simulate seasons plate appearance
   by plate appearance.
2. **Scouting Reports** (the analysis): profiles of every real GM and field
   manager, how well each would fit every team, and what-if simulations.

## Play the GM game

```powershell
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Pick a club on **Front Office** and start a career. Each season runs:
**offseason** (10-day free-agency window, trades, extensions) → **regular season**
(sim by day/week/month; the draft pauses play at the All-Star break; trade
deadline after day 120) → **postseason** (12-team bracket) → **offseason**
(awards, owner review, aging/development, contracts expire, new free agents).

| Page | What you do there |
|------|-------------------|
| Front Office | New career / load, sim controls, owner goals, results, news, save |
| Roster | 26-man roster, Triple-A/Double-A, promote/demote, release, lineup & rotation editor, player cards |
| Trade Center | Build trades; AI GMs answer in character; "What would it take?" builds a counter-offer |
| Free Agency | Bid against AI clubs, extend your own players |
| Draft | Pick when you're on the clock (or auto-draft) |
| League | Standings, leaders, player search, power rankings, awards and history |
| Finances | Payroll vs. budget, contracts, dead money, owner reviews |

**Money:** when you start a career, choose your payroll budget (Realistic, a
Custom amount, or **Unlimited**) and the other 29 clubs' budgets (Realistic, same
as yours, custom per team, or unlimited for everyone). Custom and unlimited
budgets stay fixed; realistic ones grow or shrink with winning. You can change
any club's budget later under Finances → Commissioner.

**Saving:** Streamlit doesn't keep files between visits, so download a save file
(Front Office → Save) and load it next time. Saves are ~0.5 MB.

### Where the players come from

`data/players.json` holds ~3,300 real players: every 40-man roster, everyone
still in each organization who played Triple-A or Double-A in 2026, and the
unsigned free agents, pulled from MLB's public Stats API (statsapi.mlb.com,
used here for a non-commercial educational project). To refresh it:

```powershell
python scripts/fetch_players.py
```
```powershell
python scripts/build_players.py
```

Ratings come from each player's 2024-26 MLB/AAA/AA stats: rates per plate
appearance (K, BB, HR, 3B, 2B, 1B), weighted toward recent seasons, translated
from the minors, regressed by sample size and aged one year forward. OVR/POT use
the 20-80 scouting scale.

### What's estimated or simplified

- **Salaries are estimates** except ~40 well-known contracts (MLB's API has no
  contract data). Service time comes from MLB debut dates.
- **Defense** has no public metric in the API; it's estimated from position and age.
- **Draft classes are generated** (fictional names); real amateurs aren't in the API.
- No injuries, no minor-league options, waivers, 40-man limits or Rule 5 draft;
  arbitration is formula-based.
- AI GMs use the real executives' style ratings from the Scouting Reports
  (spending appetite, trade aggressiveness, patience, win-now urgency, scouting).

---

## Scouting Reports (analysis)

Profiles all 30 MLB baseball-operations leaders, all 30 field managers and all
30 clubs, scores how well every GM and manager would fit every team (with pros
and cons), and simulates seasons where each GM and manager run the team in
their own style. Uses only the Python standard
library (3.10+).

## Quick start

```powershell
python main.py                 # interactive menu
python main.py gm Friedman     # GM profile + all 30 team fits with pros/cons
python main.py team PIT        # team playstyle + every GM ranked for it
python main.py fit Preller COL # detailed breakdown for one GM and one team
python main.py managers        # every manager, their GM, and their fit
python main.py manager Roberts # manager profile + all 30 team fits with pros/cons
python main.py matrix --csv fits.csv   # best team for every GM (+ full 30x30 CSV)
python main.py assign          # optimal league-wide GM-to-team assignment
python main.py simulate --seasons 5 --swap "Friedman=PIT" -v
python main.py compare --runs 100      # Monte Carlo: current vs optimal GMs
```

GM names match on any part of the name (`Dombrowski`, `AJ`), or use the team
abbreviation they run (`gm LAD`).

## Web app (Streamlit)

```powershell
pip install -r requirements.txt
streamlit run streamlit_app.py
```

To deploy on Streamlit Community Cloud, use branch `main` and main file path
`streamlit_app.py`.

## How it works

| File | Purpose |
|------|---------|
| `mlb_gm_sim/gms.py` | 30 GMs: background, management style, signature moves, 12 style ratings |
| `mlb_gm_sim/managers.py` | 30 field managers (plus 5 replaced in 2026): background, dugout style, highlights, 8 ratings |
| `mlb_gm_sim/manager_fit.py` | Manager fit: 60% team fit, 40% alignment with that team's GM |
| `mlb_gm_sim/teams.py` | 30 teams: resources, roster, farm, R&D, competitive window, playstyle, needs |
| `mlb_gm_sim/fit.py` | Fit engine (7 weighted components that also write the pros/cons) + Hungarian-algorithm optimal assignment |
| `mlb_gm_sim/simulate.py` | Offseason decisions (buy/sell/hold) driven by GM ratings, 162-game seasons, 12-team playoffs |
| `mlb_gm_sim/cli.py` | Command-line and interactive menu |

**Fit score (0-100)** blends: competitive window vs. win-now urgency (22%),
spending style vs. budget (20%), the org's biggest needs (20%), farm system use
(12%), analytics vs. existing R&D (10%), fixing the roster's weak spots (8%),
and market pressure (8%). The current GM gets a small institutional-knowledge
bonus.

**Simulation:** each offseason players age, prospects graduate (scaled by
development ratings), and GMs buy, sell or hold based on their win-now urgency,
patience, spending appetite, trade aggressiveness and the club's budget.
Talent is re-centered each year so the league stays zero-sum. The field manager
adds a small in-season edge (up to about 3 wins), helps prospects stick, and
matters more in the postseason.

## Caveats

Front offices were verified against MLB.com and major outlets in November
2026. Four clubs changed leaders during 2026 (Twins, Angels, Astros, Athletics);
the departed GMs are kept as "former" executives so you can still see where
they would fit. John Mozeliak is the Angels' interim GM while they search for a
permanent hire. Managers were verified the same way: six clubs changed managers
during or after 2026, and the Angels' job is open after Kurt Suzuki's option
was declined. Front offices and dugouts change often. All
ratings are subjective estimates from public track records. Edit `gms.py` and
`teams.py` to update people or test your own assumptions.
