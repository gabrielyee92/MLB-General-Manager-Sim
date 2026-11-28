# MLB General Manager Simulation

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
