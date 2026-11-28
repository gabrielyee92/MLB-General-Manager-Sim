"""The 30 top baseball-operations decision makers in MLB.

Each club's lead baseball executive is listed (some carry the title
"President of Baseball Operations" rather than "General Manager").

Verified against MLB.com and major outlets in late November 2026. Four clubs
changed leaders during 2026 (MIN, LAA, HOU, ATH); the executives they replaced
are kept with status="former" so you can still see where they would fit.
Front offices change often, so edit this file if someone has moved on.

Ratings (1-10) are subjective, built from public track records: trades,
free-agent spending, draft and development results, and reputation. They are
meant to drive the simulation, not to be an official evaluation.

Rating order for R(...):
analytics, scouting, player_dev, pitching_dev, trade_aggression, fa_spending,
patience, risk_tolerance, win_now, international, big_market, efficiency
"""
from __future__ import annotations

from .models import GM, GM_ATTRS


def R(*vals: int) -> dict[str, int]:
    keys = list(GM_ATTRS)
    assert len(vals) == len(keys), f"expected {len(keys)} ratings, got {len(vals)}"
    return dict(zip(keys, vals))


ALL_GMS: list[GM] = [
    # ------------------------------ AL EAST ------------------------------
    GM("Brian Cashman", "SVP & General Manager", "NYY", 1998,
       "Longest-tenured GM in baseball; four World Series titles (1998-2000, 2009).",
       "Uses the Yankees' financial muscle to keep a perennial contender, mixing "
       "mega free-agent deals with blockbuster trades. Strong pitching "
       "development pipeline in recent years, but criticized for lineup "
       "imbalance and an over-reliance on power.",
       ["Signed Gerrit Cole (9 yrs / $324M)", "Traded for Juan Soto (2023)",
        "Signed Max Fried (8 yrs / $218M)"],
       R(7, 6, 6, 8, 7, 9, 5, 6, 10, 7, 10, 5)),
    GM("Craig Breslow", "Chief Baseball Officer", "BOS", 2023,
       "Former MLB reliever and Yale grad; ran the Cubs' pitching development before Boston.",
       "Pitching-lab mindset with a willingness to make bold, unpopular calls. "
       "Protects a top farm system's core bats while using surplus to land "
       "frontline arms.",
       ["Traded for Garrett Crochet", "Traded Rafael Devers to SF",
        "Signed Alex Bregman"],
       R(9, 6, 8, 9, 7, 6, 6, 7, 7, 6, 7, 7)),
    GM("Ross Atkins", "EVP & General Manager", "TOR", 2015,
       "Former Guardians farm director; paired with president Mark Shapiro.",
       "Process-driven, contact-and-defense roster philosophy with heavy "
       "investment in sports science. Has shown he will spend when ownership "
       "pushes, but his clubs have had uneven postseason results.",
       ["Extended Vladimir Guerrero Jr. (14 yrs / $500M)",
        "2025 American League pennant", "Signed George Springer"],
       R(8, 6, 6, 7, 5, 7, 6, 5, 7, 6, 7, 6)),
    GM("Mike Elias", "President of Baseball Ops & GM", "BAL", 2018,
       "Former Astros scouting director; architect of the Orioles' teardown and rebuild.",
       "Draft-and-develop purist. Built one of the deepest farm systems in "
       "baseball and is reluctant to trade top prospects or commit long-term "
       "money, which has drawn criticism once the window opened.",
       ["Drafted Adley Rutschman and Jackson Holliday",
        "Traded for Corbin Burnes (2024)", "Rebuild to 101 wins in 2023"],
       R(9, 9, 9, 5, 4, 3, 9, 4, 4, 7, 5, 8)),
    GM("Erik Neander", "President of Baseball Operations", "TB", 2016,
       "Rays lifer who came up through the analytics department.",
       "Ruthlessly efficient. Sells stars a year early, wins trades on "
       "undervalued pitchers, and runs one of the best pitching labs in the "
       "sport. Rarely spends in free agency.",
       ["Traded for Randy Arozarena and Tyler Glasnow",
        "2020 AL pennant on a bottom-five payroll", "Pioneered the opener (2018)"],
       R(10, 8, 9, 10, 9, 2, 5, 8, 6, 7, 4, 10)),

    # ---------------------------- AL CENTRAL -----------------------------
    GM("Chris Antonetti", "President of Baseball Operations", "CLE", 2016,
       "Guardians' front office since 1999; works with GM Mike Chernoff.",
       "The pitching-factory model: draft and develop arms that throw strikes, "
       "build elite bullpens, play elite defense, and lock in young players "
       "early on team-friendly extensions.",
       ["Developed Shane Bieber, Tanner Bibee and Emmanuel Clase",
        "Extended Jose Ramirez below market", "Perennial small-payroll contender"],
       R(9, 8, 9, 10, 6, 2, 7, 5, 5, 6, 4, 10)),
    GM("Jeremy Zoll", "EVP & General Manager (head of baseball ops)", "MIN", 2026,
       "Twins GM since 2025 after running the farm system; took over baseball operations when Falvey left in Jan. 2026.",
       "Youngest head of baseball ops when promoted. Development-first and collaborative "
       "('a team approach'), working under tight Pohlad-family budgets after a "
       "front-office exodus (Falvey, Thad Levine, Daniel Adler).",
       ["Took over baseball operations at 35 (Jan. 2026)",
        "Earned praise from owner Tom Pohlad for his 2026 work",
        "Rebuilding the front-office staff for 2027"],
       R(8, 6, 8, 8, 5, 3, 7, 5, 4, 5, 4, 7)),
    GM("Derek Falvey", "President of Baseball & Business Ops", "MIN", 2016,
       "Former Guardians pitching strategist; youngest top executive when hired.",
       "Pitching-development first, analytically driven, working under tight "
       "ownership budgets. Willing to blow up a roster at the deadline when the "
       "season turns.",
       ["Turned Pablo Lopez / Joe Ryan into frontline starters",
        "2025 deadline sell-off", "Ended the Twins' 18-game playoff losing streak"],
       R(9, 6, 7, 9, 6, 4, 6, 5, 5, 5, 5, 7),
       status="former",
       status_note="Parted ways with the Twins on Jan. 30, 2026; joined David Stearns in the Mets' front office in fall 2026."),
    GM("J.J. Picollo", "EVP & General Manager", "KC", 2022,
       "Royals lifer who ran the farm system before taking over.",
       "Modernized a traditional organization, invested heavily in pitching, "
       "and used surprising ownership spending to turn a 106-loss team into a "
       "playoff club in one year.",
       ["Extended Bobby Witt Jr. (11 yrs / $288.8M)",
        "Signed Seth Lugo and Michael Wacha", "2024 playoff turnaround"],
       R(6, 7, 7, 7, 6, 6, 6, 6, 6, 6, 4, 7)),
    GM("Scott Harris", "President of Baseball Operations", "DET", 2022,
       "Former Giants GM and Cubs executive; Chicago native.",
       "Develop-from-within, bullpen innovation, and pitching chaos (openers, "
       "bulk guys). Has been conservative with long-term free-agent money.",
       ["Tarik Skubal development into a Cy Young winner",
        "2024 'pitching chaos' playoff run", "Rebuilt hitting development"],
       R(9, 7, 9, 9, 5, 4, 8, 6, 5, 5, 6, 8)),
    GM("Chris Getz", "General Manager", "CWS", 2023,
       "Former MLB second baseman; ran the White Sox farm system.",
       "Full teardown and prospect accumulation. Trades any veteran with value "
       "and focuses on rebuilding the player-development infrastructure.",
       ["Traded Garrett Crochet for a four-prospect package",
        "Traded Dylan Cease to San Diego",
        "Rebuilt a bottom-ranked farm into a top-10 system"],
       R(6, 7, 7, 6, 7, 2, 9, 5, 2, 5, 5, 6)),

    # ------------------------------ AL WEST ------------------------------
    GM("Randy Flores", "General Manager", "HOU", 2026,
       "Former MLB reliever (2006 champion with St. Louis); Cardinals scouting director and assistant GM since 2018.",
       "Scouting-and-draft background from the Cardinals' development system, "
       "hired to restock a thin farm. Works under an owner (Jim Crane) who is heavily "
       "involved in baseball decisions.",
       ["Ran the Cardinals' amateur drafts as scouting director",
        "Cardinals assistant GM (2018-2026)",
        "Named the Astros' 15th general manager in fall 2026"],
       R(6, 8, 7, 6, 5, 5, 6, 5, 6, 6, 5, 6)),
    GM("Dana Brown", "General Manager", "HOU", 2023,
       "Former Braves scouting VP; first Black GM in Astros history.",
       "Scout-first evaluator who trusts the eyes as much as the data. Keeps "
       "an aging contender competitive while trying to restock a thin farm.",
       ["Traded Kyle Tucker to the Cubs", "Signed Christian Walker",
        "Helped draft Spencer Strider and Michael Harris II as Atlanta's scouting VP"],
       R(6, 9, 6, 6, 7, 5, 4, 6, 8, 6, 6, 6),
       status="former",
       status_note="Fired by the Astros on Aug. 24, 2026, with the club in a first-place tie."),
    GM("Chris Young", "President of Baseball Ops & GM", "TEX", 2020,
       "Former MLB pitcher and Princeton grad; ex-MLB executive.",
       "Aggressive, all-in builder. Spent heavily to jump-start a contender and "
       "went for broke at the deadline, delivering the franchise's first title.",
       ["Signed Corey Seager and Marcus Semien ($500M combined)",
        "Traded for Max Scherzer and Jordan Montgomery", "2023 World Series title"],
       R(7, 7, 6, 7, 7, 8, 5, 8, 8, 6, 7, 5)),
    GM("Jerry Dipoto", "President of Baseball Operations", "SEA", 2015,
       "Former MLB reliever and Angels GM; nicknamed 'Trader Jerry'.",
       "The most prolific trader in baseball. Elite pitching development, "
       "but repeatedly criticized for not spending enough on the lineup.",
       ["Built a homegrown rotation (Castillo, Gilbert, Kirby, Woo)",
        "Developed Cal Raleigh", "Ended the 21-year playoff drought (2022)"],
       R(8, 7, 7, 9, 10, 3, 5, 8, 6, 7, 5, 8)),
    GM("John Mozeliak", "Interim GM & Baseball Operations Consultant", "LAA", 2026,
       "Ran the Cardinals' baseball operations for 18 years (2008-2025); 2011 World Series title.",
       "Steady, process-driven veteran brought in to stabilize the club and run the "
       "search for a permanent GM. Built consistent winners in St. Louis through "
       "development plus star trades, without big free-agent splurges.",
       ["2011 World Series title with St. Louis",
        "Traded for Paul Goldschmidt and Nolan Arenado",
        "Angels interim GM since June 2026 (contract runs through December)"],
       R(6, 7, 7, 7, 6, 5, 6, 4, 6, 5, 6, 7),
       status="interim",
       status_note="Interim only; says he will not take the permanent job. The Angels plan "
                   "to hire a full-time GM for 2027 once the sale to Stan Kroenke is approved."),
    GM("Perry Minasian", "General Manager", "LAA", 2020,
       "Former Braves and Blue Jays scouting executive.",
       "Old-school, aggressive promotion of draftees and win-now signings "
       "under a demanding owner. Has struggled to build depth or a pipeline.",
       ["Fast-tracked Zach Neto and Nolan Schanuel to MLB",
        "Kept Shohei Ohtani at the 2023 deadline", "Signed Yusei Kikuchi"],
       R(5, 7, 4, 4, 6, 6, 3, 7, 8, 5, 6, 4),
       status="former",
       status_note="Fired by the Angels in late June 2026."),
    GM("Taylor Smith", "President of Baseball Operations", "ATH", 2026,
       "Red Sox SVP & assistant GM in charge of R&D (2024-26) after seven years with the Rays.",
       "Hired at 31 as the youngest head of baseball ops in MLB. R&D-driven, Rays-style "
       "efficiency for a small-payroll club heading to Las Vegas; works with new GM "
       "Cam Castro, a Brewers player-development executive.",
       ["Ran Boston's analytics, sciences and technology departments",
        "Seven years in the Tampa Bay front office",
        "Hired Cam Castro (Brewers) as GM in Nov. 2026"],
       R(10, 6, 7, 8, 7, 2, 7, 6, 4, 5, 3, 9)),
    GM("David Forst", "General Manager", "ATH", 2015,
       "Billy Beane's longtime lieutenant in the Moneyball front office.",
       "Moneyball descendant: find undervalued skills, flip players at peak "
       "value, and survive on one of the smallest payrolls in the sport.",
       ["Extended Brent Rooker", "Drafted Nick Kurtz",
        "Matt Chapman / Matt Olson-era homegrown core"],
       R(9, 8, 7, 7, 8, 2, 6, 7, 4, 6, 3, 9),
       status="former",
       status_note="Parted ways with the Athletics on Aug. 7, 2026, after 11 seasons as GM."),

    # ------------------------------ NL EAST ------------------------------
    GM("Alex Anthopoulos", "President of Baseball Ops & GM", "ATL", 2017,
       "Former Blue Jays GM; youngest GM in baseball when hired by Toronto.",
       "Master of early, team-friendly extensions and decisive trades. Keeps "
       "elite talent under control for years at below-market cost.",
       ["Extended Ronald Acuna Jr., Ozzie Albies, Austin Riley",
        "Traded for Matt Olson and Sean Murphy", "2021 World Series title"],
       R(9, 9, 8, 8, 9, 6, 5, 7, 9, 7, 8, 9)),
    GM("Dave Dombrowski", "President of Baseball Operations", "PHI", 2020,
       "Hall of Fame-caliber resume; titles with the 1997 Marlins and 2018 Red Sox.",
       "Ultimate win-now closer. Trades prospects for stars and signs the "
       "biggest free agents, leaving future seasons to sort themselves out.",
       ["Signed Bryce Harper (inherited), Trea Turner, Kyle Schwarber",
        "Built pennant winners in four different cities", "Traded for Chris Sale (BOS)"],
       R(5, 8, 5, 6, 10, 9, 2, 9, 10, 6, 9, 4)),
    GM("David Stearns", "President of Baseball Operations", "NYM", 2023,
       "Harvard grad; former Brewers president who built small-market winners.",
       "Brewers-style process (pitching development, run prevention) now "
       "backed by Steve Cohen's unlimited budget.",
       ["Signed Juan Soto (15 yrs / $765M)", "Short-term pitching bets (Manaea, Severino) that paid off",
        "2024 NLCS run"],
       R(9, 7, 8, 9, 6, 8, 7, 6, 7, 6, 7, 8)),
    GM("Peter Bendix", "President of Baseball Operations", "MIA", 2023,
       "Former Rays GM; came up through Tampa's analytics department.",
       "Rays-style efficiency in a low-payroll market: sell veterans at peak, "
       "acquire undervalued young pitching, and rebuild through depth.",
       ["Traded Luis Arraez and Jesus Luzardo", "Rebuilt Marlins farm depth",
        "Rays 2020 pennant front office"],
       R(10, 7, 8, 8, 8, 2, 7, 7, 3, 6, 4, 9)),
    GM("Paul Toboni", "President of Baseball Operations", "WSH", 2025,
       "Former Red Sox assistant GM and amateur scouting director.",
       "Draft-and-develop builder hired to modernize a Nationals organization "
       "that lagged in analytics and player development.",
       ["Ran Boston's drafts (Roman Anthony, Kristian Campbell)",
        "Hired as the Nationals' first president of baseball ops",
        "Mandate: build an R&D department from the ground up"],
       R(8, 8, 8, 6, 5, 4, 8, 5, 3, 6, 5, 7)),

    # ---------------------------- NL CENTRAL -----------------------------
    GM("Jed Hoyer", "President of Baseball Operations", "CHC", 2020,
       "Theo Epstein's longtime partner; part of the 2016 title front office.",
       "Measured, process-oriented, and opportunistic. Prefers short-term "
       "deals over long mega-contracts and has leaned into the Asian market.",
       ["Traded for Kyle Tucker", "Signed Shota Imanaga and Seiya Suzuki",
        "Return to the postseason in 2025"],
       R(8, 7, 7, 7, 7, 5, 6, 5, 6, 7, 7, 7)),
    GM("Chaim Bloom", "President of Baseball Operations", "STL", 2025,
       "Former Rays executive and Red Sox CBO; succeeded John Mozeliak.",
       "Long-term thinker who rebuilds farm systems and won't overpay for "
       "short-term gains. Left Boston with a top-ranked prospect pipeline.",
       ["Built the farm behind Roman Anthony and Marcelo Mayer",
        "Traded Mookie Betts (BOS)", "Rays-style development background"],
       R(9, 8, 9, 7, 6, 3, 9, 5, 3, 6, 6, 8)),
    GM("Matt Arnold", "President of Baseball Ops & GM", "MIL", 2020,
       "Former Rays executive; succeeded David Stearns in Milwaukee.",
       "Small-market excellence: trade stars before free agency, develop arms, "
       "and keep winning the NL Central on a modest payroll.",
       ["Traded Corbin Burnes and Devin Williams", "Developed Jackson Chourio",
        "MLB's best record in 2025"],
       R(9, 8, 8, 9, 7, 2, 6, 6, 6, 7, 3, 10)),
    GM("Nick Krall", "President of Baseball Ops & GM", "CIN", 2019,
       "Reds front office since 2003.",
       "Opportunistic trader working with a limited budget. Has built a young "
       "athletic core but has struggled to supplement it with impact bats.",
       ["Traded Luis Castillo for Noelvi Marte and Edwin Arroyo",
        "Hunter Greene extension", "Turned Sonny Gray into Chase Petty"],
       R(6, 7, 7, 7, 7, 3, 6, 5, 5, 6, 4, 7)),
    GM("Ben Cherington", "General Manager", "PIT", 2019,
       "Former Red Sox GM who built much of the 2018 champion core.",
       "Patient, conservative draft-and-develop approach in a market with "
       "minimal ownership spending. Excellent at acquiring pitching, slower "
       "at developing hitters.",
       ["Drafted Paul Skenes", "Extended Mitch Keller",
        "Built 2013-18 Red Sox farm (Betts, Bogaerts)"],
       R(7, 8, 6, 8, 4, 2, 9, 3, 3, 5, 4, 6)),

    # ------------------------------ NL WEST ------------------------------
    GM("Andrew Friedman", "President of Baseball Operations", "LAD", 2014,
       "Ex-Wall Street analyst who built the Rays before taking over the Dodgers.",
       "The modern superteam model: elite analytics and development, a deep "
       "farm, and an owner who lets him outspend everyone using contract "
       "deferrals. Rarely loses a trade.",
       ["Signed Shohei Ohtani (10 yrs / $700M) and Yoshinobu Yamamoto",
        "World Series titles in 2020, 2024 and 2025",
        "Traded for Mookie Betts and Tyler Glasnow"],
       R(10, 8, 10, 10, 8, 9, 7, 7, 9, 10, 10, 9)),
    GM("A.J. Preller", "President of Baseball Ops & GM", "SD", 2014,
       "Former Rangers international scouting director; famous for relentless travel.",
       "Maximum aggression. Trades away entire farm systems, hands out mega "
       "contracts, and swings at every star available.",
       ["Traded for Juan Soto and signed Manny Machado / Xander Bogaerts",
        "Signed Fernando Tatis Jr. (14 yrs / $340M)", "2022 NLCS run"],
       R(6, 9, 6, 6, 10, 8, 2, 10, 9, 10, 7, 5)),
    GM("Buster Posey", "President of Baseball Operations", "SF", 2024,
       "Former Giants catcher, 2012 NL MVP, three-time champion; no prior front-office job.",
       "Player's perspective and a desire to win quickly. Willing to take big "
       "swings, but still building the scouting and analytics depth of an "
       "experienced executive.",
       ["Traded for Rafael Devers", "Signed Willy Adames (7 yrs / $182M)",
        "Hired college coach Tony Vitello as manager"],
       R(5, 6, 5, 6, 7, 7, 5, 7, 8, 5, 8, 5)),
    GM("Mike Hazen", "EVP & General Manager", "ARI", 2016,
       "Former Red Sox GM; part of the Boston 2004-era front office.",
       "Balanced builder who blends athleticism and speed with smart, "
       "measured spending. Took a 110-loss club to the 2023 World Series.",
       ["Signed Corbin Burnes (6 yrs / $210M)", "Drafted Corbin Carroll",
        "2023 National League pennant"],
       R(8, 8, 7, 6, 6, 6, 6, 6, 7, 6, 5, 7)),
    GM("Paul DePodesta", "President of Baseball Operations", "COL", 2025,
       "The real-life Moneyball analyst; former Dodgers GM and Cleveland Browns strategy chief.",
       "Data-first, outside-the-box thinker hired to drag the Rockies' "
       "traditional, insular organization into the modern era.",
       ["Moneyball-era Athletics front office", "Dodgers GM (2004-05)",
        "Hired to overhaul Colorado's R&D and pitching approach"],
       R(10, 5, 6, 5, 6, 4, 7, 7, 4, 5, 6, 9)),
]

# The 30 executives running a club right now (used for fits, assignment, sims)
GMS: list[GM] = [g for g in ALL_GMS if not g.is_former]
# Executives who ran a club at the start of 2026 but have since left
FORMER_GMS: list[GM] = [g for g in ALL_GMS if g.is_former]
GM_BY_TEAM: dict[str, GM] = {g.team: g for g in GMS}

assert len(GMS) == 30 and len(GM_BY_TEAM) == 30, "need exactly one current GM per team"
