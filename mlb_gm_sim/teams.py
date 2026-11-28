"""All 30 MLB clubs with their organizational profile and playstyle.

Profiles describe each club heading into the 2026 season. Ratings (1-10) are
subjective estimates; edit them freely to test your own assumptions.

payroll_capacity  what the market / revenue can support
owner_spend       how willing ownership actually is to spend
roster            current big-league talent
farm              farm system strength
analytics_infra   existing R&D / tech / sports-science investment
window            contend | bubble | retool | rebuild
needs             GM attributes the club most needs from its top executive

Playstyle order for P(...): power, contact, speed, defense, rotation, bullpen
"""
from __future__ import annotations

from .models import PLAYSTYLE_ATTRS, Team


def P(*vals: int) -> dict[str, int]:
    keys = list(PLAYSTYLE_ATTRS)
    assert len(vals) == len(keys)
    return dict(zip(keys, vals))


TEAMS: list[Team] = [
    # ------------------------------ AL EAST ------------------------------
    Team("NYY", "New York Yankees", "AL", "East", "large", 10, 8, 8, 5, 7, "contend",
         P(10, 5, 5, 6, 8, 7), ["player_dev", "efficiency", "big_market"],
         "Slug-first lineup built around Aaron Judge, power arms at the top of "
         "the rotation, and a 'World Series or bust' mandate every year.",
         "Short porch in right field rewards left-handed power."),
    Team("BOS", "Boston Red Sox", "AL", "East", "large", 9, 6, 7, 8, 7, "contend",
         P(7, 7, 6, 5, 7, 6), ["pitching_dev", "trade_aggression", "big_market"],
         "Young, athletic core of homegrown bats (Anthony, Mayer, Campbell) "
         "with a rotation built through trades.",
         "Fenway's Green Monster favors line-drive, pull-side hitters."),
    Team("TOR", "Toronto Blue Jays", "AL", "East", "large", 8, 9, 8, 4, 8, "contend",
         P(6, 9, 5, 8, 6, 6), ["player_dev", "scouting", "pitching_dev"],
         "Contact-heavy, low-strikeout lineup around Vladimir Guerrero Jr., "
         "strong defense, and an ownership group that just spent big.",
         "2025 American League champions."),
    Team("BAL", "Baltimore Orioles", "AL", "East", "mid", 6, 7, 6, 6, 9, "bubble",
         P(7, 5, 6, 6, 4, 5), ["pitching_dev", "fa_spending", "win_now"],
         "Homegrown position-player core (Henderson, Rutschman, Holliday) in "
         "search of a rotation; new ownership more willing to spend.",
         "Left-field wall moved back, suppressing right-handed power."),
    Team("TB", "Tampa Bay Rays", "AL", "East", "small", 2, 4, 6, 7, 10, "bubble",
         P(4, 6, 8, 8, 7, 8), ["efficiency", "pitching_dev", "trade_aggression"],
         "Pitching, defense, speed, and platoons. Constant roster churn and "
         "the most efficient payroll model in baseball.",
         "New ownership and an unsettled long-term stadium situation."),

    # ---------------------------- AL CENTRAL -----------------------------
    Team("CLE", "Cleveland Guardians", "AL", "Central", "small", 3, 3, 6, 7, 9, "bubble",
         P(3, 6, 7, 8, 7, 9), ["efficiency", "player_dev", "pitching_dev"],
         "Run prevention: strike-throwing starters, a dominant bullpen, and "
         "elite defense, with a lineup that chronically lacks power.",
         "One of baseball's lowest payrolls despite steady contention."),
    Team("MIN", "Minnesota Twins", "AL", "Central", "mid", 4, 3, 4, 7, 7, "retool",
         P(6, 5, 4, 5, 6, 4), ["efficiency", "player_dev", "patience"],
         "Pitching-development club whose stars are often hurt; ownership has "
         "slashed payroll and the 2025 deadline sell-off reset the roster.",
         "Derek Falvey left in Jan. 2026; GM Jeremy Zoll now runs baseball ops. "
         "Ownership explored a sale of the franchise."),
    Team("KC", "Kansas City Royals", "AL", "Central", "mid", 5, 7, 6, 4, 5, "bubble",
         P(4, 7, 7, 8, 8, 5), ["analytics", "scouting", "player_dev"],
         "Bobby Witt Jr. plus a deep, durable rotation and strong defense, but "
         "a lineup short on outfield power.",
         "Kauffman Stadium's big outfield rewards speed and defense."),
    Team("DET", "Detroit Tigers", "AL", "Central", "mid", 6, 6, 7, 8, 8, "contend",
         P(5, 5, 6, 7, 8, 6), ["fa_spending", "trade_aggression", "win_now"],
         "Tarik Skubal-led pitching staff with creative bullpen usage and a "
         "deep farm still graduating bats.",
         "Skubal's free agency after 2026 makes this window urgent."),
    Team("CWS", "Chicago White Sox", "AL", "Central", "mid", 6, 2, 2, 7, 4, "rebuild",
         P(4, 4, 6, 5, 3, 3), ["player_dev", "analytics", "patience"],
         "Deep teardown after a 121-loss 2024; the farm is rising but the MLB "
         "roster is one of the weakest in baseball.",
         "Ownership has kept payroll near the bottom of the league."),

    # ------------------------------ AL WEST ------------------------------
    Team("HOU", "Houston Astros", "AL", "West", "large", 7, 7, 6, 3, 7, "bubble",
         P(6, 6, 5, 6, 6, 7), ["scouting", "player_dev", "international"],
         "Aging dynasty core (Altuve, Alvarez) with a thin farm after years of "
         "deadline deals and lost draft picks.",
         "Fired GM Dana Brown in Aug. 2026 and hired Randy Flores; owner Jim Crane "
         "is closely involved in baseball decisions."),
    Team("TEX", "Texas Rangers", "AL", "West", "mid", 7, 6, 6, 4, 6, "bubble",
         P(6, 4, 5, 7, 8, 5), ["player_dev", "efficiency", "scouting"],
         "Expensive veteran core (Seager, Semien, deGrom, Eovaldi) with an "
         "offense that has sputtered since the 2023 title.",
         "Lost its regional TV deal, pressuring payroll."),
    Team("SEA", "Seattle Mariners", "AL", "West", "mid", 6, 6, 8, 8, 8, "contend",
         P(8, 4, 6, 6, 9, 7), ["fa_spending", "player_dev", "win_now"],
         "Homegrown elite rotation and Cal Raleigh's power, with a lineup that "
         "strikes out a lot; on the verge of a first pennant.",
         "T-Mobile Park is one of the most pitcher-friendly parks in MLB."),
    Team("LAA", "Los Angeles Angels", "AL", "West", "large", 7, 5, 3, 2, 3, "retool",
         P(6, 4, 5, 5, 3, 3), ["analytics", "player_dev", "pitching_dev", "scouting"],
         "Star-dependent roster with a bottom-tier farm, weak pitching "
         "development, and an owner who resists full rebuilds.",
         "Fired GM Perry Minasian in June 2026; first 100-loss season in franchise "
         "history; sale to Stan Kroenke pending and a permanent GM search underway."),
    Team("ATH", "Athletics", "AL", "West", "small", 2, 3, 5, 7, 7, "retool",
         P(8, 5, 5, 5, 3, 5), ["pitching_dev", "efficiency", "patience"],
         "Young slugging core (Kurtz, Rooker, Wilson) in a temporary "
         "Sacramento home; pitching is the missing piece.",
         "Parted ways with David Forst in Aug. 2026; new leadership (Taylor Smith, "
         "Cam Castro) for the move to Las Vegas after 2027."),

    # ------------------------------ NL EAST ------------------------------
    Team("ATL", "Atlanta Braves", "NL", "East", "large", 8, 7, 7, 4, 9, "contend",
         P(8, 6, 6, 6, 7, 6), ["pitching_dev", "player_dev", "scouting"],
         "Extension-built core (Acuna, Riley, Olson) and analytics-heavy "
         "pitching; coming off an injury-wrecked 2025.",
         "Revenue boosted by the Battery Atlanta development."),
    Team("PHI", "Philadelphia Phillies", "NL", "East", "large", 9, 8, 8, 5, 6, "contend",
         P(9, 6, 4, 4, 9, 6), ["player_dev", "analytics", "efficiency"],
         "Star-studded, aging lineup (Harper, Turner, Schwarber) and one of "
         "the best rotations in baseball; defense is a weakness.",
         "Fan base and ownership expect a title now."),
    Team("NYM", "New York Mets", "NL", "East", "large", 10, 10, 8, 7, 8, "contend",
         P(8, 7, 6, 6, 6, 6), ["pitching_dev", "big_market", "player_dev"],
         "Juan Soto and the highest payroll in baseball, plus a rising farm; "
         "the rotation needs reliable frontline arms.",
         "Steve Cohen will outspend anyone."),
    Team("MIA", "Miami Marlins", "NL", "East", "small", 2, 2, 4, 7, 8, "retool",
         P(3, 6, 7, 6, 6, 4), ["efficiency", "player_dev", "trade_aggression"],
         "Young pitching surplus and few proven bats, operating on one of "
         "baseball's lowest payrolls.",
         "Ownership rarely spends in free agency."),
    Team("WSH", "Washington Nationals", "NL", "East", "mid", 5, 4, 3, 6, 3, "rebuild",
         P(5, 5, 8, 4, 4, 3), ["analytics", "pitching_dev", "player_dev"],
         "James Wood and CJ Abrams lead a young, toolsy roster; the club is "
         "rebuilding its analytics and development operations.",
         "New front office after Mike Rizzo's 2025 dismissal."),

    # ---------------------------- NL CENTRAL -----------------------------
    Team("CHC", "Chicago Cubs", "NL", "Central", "large", 8, 5, 7, 6, 8, "contend",
         P(6, 7, 7, 8, 6, 6), ["fa_spending", "pitching_dev", "win_now"],
         "Athletic, elite-defense club (Crow-Armstrong) with a pitching staff "
         "in need of a true ace; ownership spends cautiously for a big market.",
         "Wrigley's wind changes how the park plays day to day."),
    Team("STL", "St. Louis Cardinals", "NL", "Central", "mid", 6, 4, 4, 6, 5, "rebuild",
         P(5, 6, 5, 7, 4, 5), ["player_dev", "analytics", "patience"],
         "Proud organization in a reset year, cutting payroll and modernizing "
         "a once-envied development system.",
         "Leadership handoff from John Mozeliak to Chaim Bloom."),
    Team("MIL", "Milwaukee Brewers", "NL", "Central", "small", 3, 5, 8, 8, 9, "contend",
         P(5, 7, 9, 8, 7, 8), ["efficiency", "pitching_dev", "scouting"],
         "Speed, defense, and pitching development; keeps winning the division "
         "despite trading stars before free agency.",
         "Small market; very rarely signs big free agents."),
    Team("CIN", "Cincinnati Reds", "NL", "Central", "small", 3, 4, 6, 6, 6, "bubble",
         P(6, 5, 8, 6, 8, 5), ["analytics", "efficiency", "player_dev"],
         "Elly De La Cruz's speed plus a young, hard-throwing rotation; the "
         "lineup lacks consistent impact bats.",
         "Great American Ball Park is a home-run haven."),
    Team("PIT", "Pittsburgh Pirates", "NL", "Central", "small", 2, 2, 4, 7, 6, "retool",
         P(2, 4, 5, 6, 9, 5), ["player_dev", "fa_spending", "efficiency"],
         "Paul Skenes and an elite young rotation paired with one of the worst "
         "offenses in baseball.",
         "Ownership is among the lowest spenders in MLB."),

    # ------------------------------ NL WEST ------------------------------
    Team("LAD", "Los Angeles Dodgers", "NL", "West", "large", 10, 10, 10, 8, 10, "contend",
         P(9, 8, 6, 7, 8, 7), ["big_market", "win_now", "international"],
         "The superteam: Ohtani, Betts, Freeman, Yamamoto, a deep farm, and "
         "the best analytics department in baseball.",
         "Back-to-back World Series champions (2024, 2025)."),
    Team("SD", "San Diego Padres", "NL", "West", "mid", 6, 5, 7, 2, 6, "contend",
         P(6, 7, 6, 7, 7, 9), ["player_dev", "efficiency", "scouting"],
         "Star-heavy roster (Machado, Tatis, Merrill) with an elite bullpen "
         "and a farm drained by years of trades.",
         "Ownership transition after Peter Seidler's death."),
    Team("SF", "San Francisco Giants", "NL", "West", "large", 7, 7, 6, 5, 5, "bubble",
         P(5, 6, 5, 8, 7, 6), ["analytics", "player_dev", "scouting"],
         "Pitching and defense with an offense searching for stars; new "
         "leadership is pushing to win quickly.",
         "Oracle Park suppresses power, especially to right field."),
    Team("ARI", "Arizona Diamondbacks", "NL", "West", "mid", 5, 6, 6, 5, 7, "bubble",
         P(6, 7, 8, 6, 6, 4), ["pitching_dev", "efficiency", "fa_spending"],
         "Speed, contact, and athleticism (Carroll, Marte) with a pitching "
         "staff that hasn't been healthy or deep enough.",
         "Payroll limits after the club's post-2023 spending push."),
    Team("COL", "Colorado Rockies", "NL", "West", "mid", 5, 4, 1, 5, 2, "rebuild",
         P(4, 4, 5, 6, 2, 2), ["analytics", "pitching_dev", "player_dev"],
         "Historically bad pitching and an insular, traditional front office "
         "after a 119-loss 2025.",
         "Coors Field altitude makes pitching development uniquely difficult."),
]

TEAM_BY_ABBR: dict[str, Team] = {t.abbr: t for t in TEAMS}
