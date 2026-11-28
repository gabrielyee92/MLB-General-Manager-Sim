"""Field managers: the person in the dugout for each club.

Verified against MLB.com, ESPN and major outlets in late November 2026.
Managers who were fired or replaced during 2026 are kept with
status="former" so you can still see where they would fit.

Statuses:
  current   managing the club now
  incoming  hired this offseason; first season with the club is 2027
  outgoing  managed the club in 2026 but won't return (job is open)
  former    no longer with the club

Ratings (1-10) are subjective, built from public track records.
Rating order for R(...):
tactics, bullpen, analytics, player_dev, clubhouse, aggressiveness,
experience, media
"""
from __future__ import annotations

from .models import MANAGER_ATTRS, Manager


def R(*vals: int) -> dict[str, int]:
    keys = list(MANAGER_ATTRS)
    assert len(vals) == len(keys), f"expected {len(keys)} ratings, got {len(vals)}"
    return dict(zip(keys, vals))


ALL_MANAGERS: list[Manager] = [
    # ------------------------------ AL EAST ------------------------------
    Manager("Aaron Boone", "NYY", 2018,
            "Former All-Star third baseman and ESPN broadcaster; hired with no prior coaching experience.",
            "Calm, analytics-aligned, and fiercely protective of his players in public. "
            "Consistently wins in the regular season; his in-game and bullpen decisions "
            "draw heavy second-guessing in October.",
            ["2024 American League pennant", "Managing the Yankees since 2018",
             "Famous for his ejections defending players"],
            R(6, 7, 8, 6, 8, 5, 8, 9)),
    Manager("Chad Tracy", "BOS", 2026,
            "Former Triple-A Worcester manager and son of ex-MLB manager Jim Tracy.",
            "Knows most of the roster from the minors and leans into young players. "
            "Took over as interim after Alex Cora's April firing, sparked a 27-3 summer "
            "run, and was named permanent manager in September 2026.",
            ["Named interim manager April 2026, permanent Sept. 22, 2026",
             "Three-year deal through 2029", "27-3 stretch from July 3 to Aug. 7, 2026"],
            R(7, 7, 8, 9, 8, 6, 3, 6)),
    Manager("John Schneider", "TOR", 2022,
            "Blue Jays lifer who caught in the system and managed in the minors.",
            "Front-office aligned, defense-first, and comfortable with platoons. Took the "
            "Blue Jays to the 2025 World Series.",
            ["2025 American League pennant", "Took over mid-2022 and made the playoffs that year",
             "Club exercised his 2026 option"],
            R(7, 7, 8, 7, 8, 6, 6, 7)),
    Manager("Craig Albernaz", "BAL", 2026,
            "Former minor-league catcher and Guardians coach; first MLB managing job.",
            "Communicator and catcher's-eye strategist hired to bring Cleveland-style "
            "pitching and fundamentals to a young Orioles core.",
            ["Hired for the 2026 season", "Came from Cleveland's coaching staff",
             "Known for game-planning and catcher development"],
            R(6, 6, 8, 8, 8, 5, 3, 5)),
    Manager("Kevin Cash", "TB", 2015,
            "Former MLB catcher; longest-tenured manager in the AL East.",
            "The model for the modern, front-office-integrated manager: openers, heavy "
            "platooning, aggressive matchups, and the best bullpen management in "
            "baseball. Gets the most out of low-payroll rosters.",
            ["AL pennants in 2020 and 2026", "AL Manager of the Year 2020 and 2021",
             "Popularized the opener (2018)"],
            R(9, 10, 10, 8, 8, 8, 9, 5)),

    # ---------------------------- AL CENTRAL -----------------------------
    Manager("Stephen Vogt", "CLE", 2024,
            "Former All-Star catcher; won Manager of the Year as a rookie skipper.",
            "Energetic communicator who trusts his elite bullpen and pushes the running "
            "game. Excels at keeping a low-payroll roster relentlessly competitive.",
            ["2024 AL Manager of the Year in his first season",
             "2024 AL Central title", "Two-time All-Star catcher"],
            R(8, 9, 8, 8, 9, 7, 5, 5)),
    Manager("Derek Shelton", "MIN", 2026,
            "Managed the Pirates (2020-25) after coaching stints with Minnesota and others.",
            "Patient teacher suited to a young, budget-limited roster. Analytics-friendly "
            "with a development focus; his Pittsburgh teams rarely had the talent to win.",
            ["Twins hire for the 2026 season", "Managed Paul Skenes' rookie year",
             "Former Twins bench coach"],
            R(5, 6, 8, 8, 7, 5, 6, 5)),
    Manager("Matt Quatraro", "KC", 2023,
            "Former Rays bench coach under Kevin Cash.",
            "Rays-school tactician with strong pitching and run-prevention instincts. "
            "Guided a historic one-year turnaround in 2024.",
            ["Led the Royals from 106 losses to the 2024 playoffs",
             "Former Rays bench coach", "Strong rotation and defense identity"],
            R(7, 7, 8, 7, 7, 6, 5, 5)),
    Manager("A.J. Hinch", "DET", 2021,
            "Former catcher and Diamondbacks/Astros manager; Stanford grad.",
            "One of the sharpest tactical minds in the sport: creative bullpen usage "
            "('pitching chaos'), deep platoons, and total alignment with analytics.",
            ["2017 World Series title with Houston",
             "Suspended for 2020 over the Astros' sign-stealing scandal",
             "Tigers' 2024 'pitching chaos' playoff run"],
            R(9, 9, 9, 7, 8, 8, 9, 7)),
    Manager("Will Venable", "CWS", 2025,
            "Former MLB outfielder and Princeton two-sport athlete; Rangers associate manager on the 2023 title team.",
            "Even-keeled teacher hired to grow young players through a deep rebuild.",
            ["Rangers associate manager, 2023 World Series title",
             "Managing the White Sox rebuild since 2025", "Former Cubs and Red Sox coach"],
            R(6, 6, 8, 8, 8, 7, 4, 5)),

    # ------------------------------ AL WEST ------------------------------
    Manager("Brad Ausmus", "HOU", 2026,
            "Former All-Star Astros catcher; managed the Tigers (2014-17) and Angels (2019).",
            "Experienced, measured, and analytically literate. Returns to the franchise he "
            "starred for after serving as a Yankees bench coach.",
            ["Managed Detroit to the 2014 AL Central title",
             "Yankees bench coach before this hire", "Hired by Houston on Nov. 11, 2026"],
            R(6, 6, 7, 6, 7, 5, 7, 6),
            status="incoming",
            status_note="Hired Nov. 11, 2026; replaces Joe Espada starting in 2027."),
    Manager("Skip Schumaker", "TEX", 2026,
            "Former Cardinals utility man; Marlins manager (2023-24).",
            "High-energy players' manager who pushes aggressive baserunning and wins "
            "close games with thin rosters.",
            ["2023 NL Manager of the Year (Marlins)", "Replaced Bruce Bochy for 2026",
             "Former Padres and Cardinals coach"],
            R(7, 7, 7, 7, 9, 7, 6, 6)),
    Manager("Jason Kanzler", "SEA", 2026,
            "Ex-high-school chemistry teacher turned Astros hitting coach and Cubs director of player development (2024-26).",
            "First-time manager with a player-development and hitting background, hired "
            "to fix Seattle's offense and push the organization.",
            ["Hired Nov. 3, 2026", "Astros coach on the 2022 World Series staff",
             "Ran the Cubs' minor-league system"],
            R(5, 5, 9, 9, 8, 6, 1, 4),
            status="incoming",
            status_note="Hired Nov. 3, 2026; replaces Dan Wilson starting in 2027."),
    Manager("Kurt Suzuki", "LAA", 2026,
            "Former All-Star catcher who won the 2019 World Series with Washington.",
            "Player-friendly first-time manager handed a thin, top-heavy roster. The "
            "Angels lost 100 games for the first time in franchise history.",
            ["2019 World Series champion (as a player)", "Managed the Angels in 2026",
             "Staying on as an Angels special assistant"],
            R(5, 5, 6, 6, 8, 5, 2, 5),
            status="outgoing",
            status_note="Angels declined his 2027 option on Oct. 21, 2026. The job is open "
                        "until the club hires a permanent GM, who will pick the next manager."),
    Manager("Mark Kotsay", "ATH", 2022,
            "Former MLB outfielder and longtime A's coach.",
            "Steady developer of young hitters through relocation chaos; his A's lineups "
            "outperform their payroll.",
            ["Managed the A's through their move out of Oakland",
             "Oversaw the rise of Nick Kurtz and Lawrence Butler", "Former A's bench coach"],
            R(6, 6, 7, 8, 8, 6, 6, 4)),

    # ------------------------------ NL EAST ------------------------------
    Manager("Walt Weiss", "ATL", 2026,
            "Managed the Rockies (2013-16); Braves bench coach under Brian Snitker (2018-25).",
            "Continuity hire who knows the core intimately; calm and communicative.",
            ["Succeeded Brian Snitker for 2026", "1988 AL Rookie of the Year",
             "Braves bench coach on the 2021 title team"],
            R(6, 7, 8, 6, 8, 5, 7, 6)),
    Manager("Don Mattingly", "PHI", 2026,
            "Yankees legend (1985 AL MVP); managed the Dodgers (2011-15) and Marlins (2016-22).",
            "Veteran steadying presence. Took over from Rob Thomson in April 2026 and "
            "turned the season around; father of Phillies GM Preston Mattingly.",
            ["Went 79-55 after taking over in 2026", "2020 NL Manager of the Year",
             "Two-year deal through 2028"],
            R(7, 6, 7, 6, 8, 5, 9, 8)),
    Manager("Andy Green", "NYM", 2026,
            "Managed the Padres (2016-19); Mets SVP of player development before taking over.",
            "Analytical, development-minded and closely aligned with David Stearns. "
            "Promoted from interim to permanent manager in September 2026.",
            ["Interim manager from June 26, 2026", "Three-year deal (Sept. 2026)",
             "Ran the Mets' player development (2024-26)"],
            R(6, 6, 9, 8, 7, 6, 6, 6)),
    Manager("Clayton McCullough", "MIA", 2025,
            "Former Dodgers first-base coach and minor-league manager.",
            "Dodgers-trained developer working with a young, low-payroll roster.",
            ["Marlins manager since 2025", "Dodgers coach on the 2024 title team",
             "Longtime Dodgers minor-league manager"],
            R(6, 6, 9, 8, 7, 6, 3, 4)),
    Manager("Blake Butera", "WSH", 2026,
            "Former Rays minor-league manager and player-development executive.",
            "Young, data-fluent teacher hired to grow a toolsy, rebuilding roster under "
            "a modernized front office.",
            ["Hired for the 2026 season", "One of MLB's youngest managers",
             "Rays player-development background"],
            R(6, 6, 9, 8, 7, 6, 2, 4)),

    # ---------------------------- NL CENTRAL -----------------------------
    Manager("Craig Counsell", "CHC", 2024,
            "Former Brewers infielder and the Brewers' winningest manager.",
            "Elite tactician and bullpen manager, comfortable with data and with big "
            "personalities. Left Milwaukee on a record contract.",
            ["Record five-year, $40M deal with Chicago",
             "Brewers' winningest manager (2015-23)", "Two World Series rings as a player"],
            R(9, 9, 9, 8, 8, 7, 9, 8)),
    Manager("Oliver Marmol", "STL", 2022,
            "Longtime Cardinals minor-league manager and coach; youngest MLB manager when hired.",
            "Straightforward communicator overseeing a reset under Chaim Bloom.",
            ["2022 NL Central title as a rookie manager",
             "Managing through the Bloom-era rebuild", "Former Cardinals bench coach"],
            R(6, 6, 7, 7, 6, 6, 6, 5)),
    Manager("Pat Murphy", "MIL", 2024,
            "Longtime college coach (Notre Dame, Arizona State) and Brewers bench coach (2016-23).",
            "Fiery, beloved players' manager who maximizes speed, defense and the bullpen.",
            ["2026 World Series title (Brewers' first)",
             "NL Manager of the Year 2024, 2025 and 2026", "Franchise-record 103 wins in 2026"],
            R(8, 8, 8, 8, 10, 8, 7, 5)),
    Manager("Terry Francona", "CIN", 2025,
            "Future Hall of Famer; managed the Phillies, Red Sox and Guardians.",
            "Master of clubhouse chemistry and bullpen deployment; came out of retirement "
            "to lead the Reds.",
            ["World Series titles in 2004 and 2007 (Red Sox)",
             "Three-time AL Manager of the Year", "Among the winningest managers in history"],
            R(9, 9, 8, 7, 10, 6, 10, 7)),
    Manager("Don Kelly", "PIT", 2025,
            "Pittsburgh-area native and former utility player; took over in May 2025.",
            "Positive, development-focused leader of a young, pitching-rich club.",
            ["Promoted from bench coach in May 2025", "Former Pirates bench coach",
             "Hometown hire"],
            R(6, 6, 7, 7, 8, 5, 3, 4)),

    # ------------------------------ NL WEST ------------------------------
    Manager("Dave Roberts", "LAD", 2016,
            "Former outfielder famous for the 2004 Red Sox stolen base; Padres coach before L.A.",
            "Manages superstars and an elite front office seamlessly. Aggressive with "
            "his bullpen and unflappable under the brightest spotlight.",
            ["World Series titles in 2020, 2024 and 2025", "2016 NL Manager of the Year",
             "Managing the Dodgers since 2016"],
            R(8, 8, 9, 7, 9, 7, 10, 10)),
    Manager("Craig Stammen", "SD", 2026,
            "Former Padres reliever who moved into the front office after retiring.",
            "First-time manager with a pitcher's view of the game and the respect of a "
            "veteran clubhouse.",
            ["Succeeded Mike Shildt for 2026", "Padres front-office background",
             "Longtime MLB reliever (Nationals, Padres)"],
            R(5, 6, 7, 6, 8, 5, 1, 5)),
    Manager("Tony Vitello", "SF", 2026,
            "Tennessee head coach (2018-25); first manager hired straight from college.",
            "Intense motivator who wants athletic, aggressive, high-effort baseball. "
            "Still learning MLB-level bullpen and roster management.",
            ["2024 College World Series title with Tennessee",
             "First manager ever hired directly from a college dugout", "Giants committed to him after a tough 2026"],
            R(6, 5, 6, 8, 9, 9, 1, 6)),
    Manager("Torey Lovullo", "ARI", 2017,
            "Former Red Sox bench coach; longest-tenured manager in Diamondbacks history.",
            "Supportive, communicative players' manager who embraces data and youth.",
            ["2023 NL pennant", "2017 NL Manager of the Year",
             "New two-year deal after the 2026 season"],
            R(7, 6, 8, 7, 9, 6, 9, 5)),
    Manager("Warren Schaeffer", "COL", 2025,
            "Longtime Rockies minor-league manager and MLB coach.",
            "Organizational lifer working to develop young players in the toughest "
            "pitching environment in baseball.",
            ["Interim manager from May 2025 after Bud Black's firing",
             "Named full-time manager Nov. 2025", "Kept on by Paul DePodesta"],
            R(5, 5, 6, 7, 7, 5, 2, 4)),

    # ----------------------- FORMER (left during 2026) -------------------
    Manager("Alex Cora", "BOS", 2018,
            "Former MLB infielder and Astros bench coach (2017).",
            "Elite communicator and aggressive tactician who won a title in his first year.",
            ["2018 World Series title", "Managed Boston 2018-19 and 2021-26",
             "Turned down the Phillies job in Oct. 2026"],
            R(9, 8, 8, 7, 8, 8, 9, 9),
            status="former",
            status_note="Fired by the Red Sox on Apr. 25, 2026; told the Phillies he "
                        "won't manage in 2027."),
    Manager("Rob Thomson", "PHI", 2022,
            "Longtime Yankees coach and Phillies bench coach before taking over in 2022.",
            "Calm, trusted players' manager who led a talented veteran roster deep into October.",
            ["2022 NL pennant", "Back-to-back NLCS trips", "Offered a special-assistant role"],
            R(7, 7, 8, 6, 9, 5, 7, 7),
            status="former",
            status_note="Fired by the Phillies on Apr. 28, 2026, after a 9-19 start."),
    Manager("Carlos Mendoza", "NYM", 2024,
            "Longtime Yankees coach and minor-league manager.",
            "Positive, analytically comfortable communicator; led the 2024 Mets to the NLCS.",
            ["2024 NLCS run", "Former Yankees bench coach", "Mets manager 2024-26"],
            R(7, 7, 8, 7, 8, 6, 5, 7),
            status="former",
            status_note="Fired by the Mets on June 26, 2026."),
    Manager("Joe Espada", "HOU", 2024,
            "Astros bench coach on the 2022 title team; succeeded Dusty Baker.",
            "Detail-oriented, analytically fluent manager of an aging contender.",
            ["2024 AL West title", "Astros bench coach (2018-23)",
             "Finalist for the Mariners job in 2026"],
            R(6, 7, 8, 6, 7, 5, 5, 6),
            status="former",
            status_note="Astros did not renew his contract after the 2026 season."),
    Manager("Dan Wilson", "SEA", 2024,
            "Former Mariners catcher and franchise icon.",
            "Steady, pitcher-friendly manager who led Seattle to the 2025 ALCS.",
            ["2025 AL West title and ALCS", "Mariners Hall of Famer", "Took over in Aug. 2024"],
            R(6, 7, 8, 6, 8, 5, 4, 5),
            status="former",
            status_note="Out after a 76-86 season in 2026."),
]

MANAGERS: list[Manager] = [m for m in ALL_MANAGERS if not m.is_former]
FORMER_MANAGERS: list[Manager] = [m for m in ALL_MANAGERS if m.is_former]
MANAGER_BY_TEAM: dict[str, Manager] = {m.team: m for m in MANAGERS}

assert len(MANAGERS) == 30 and len(MANAGER_BY_TEAM) == 30, "need one manager per team"
