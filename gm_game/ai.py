"""AI front offices: roster upkeep, depth signings and deadline deals."""
from __future__ import annotations

from .freeagency import asking, free_agents, sign
from .models import League
from .roster import auto_roster, roster_problems, validate_depth
from .trades import ai_deadline_trades


def fill_depth(lg: League, abbr: str) -> None:
    """Make sure the organization has enough healthy bodies to field a roster."""
    org = [p for p in lg.players.values() if p.org == abbr and p.level in ("MLB", "AAA", "AA")]
    pitchers = sum(1 for p in org if p.role in ("SP", "RP"))
    hitters = sum(1 for p in org if p.is_hitter)
    catchers = sum(1 for p in org if p.pos == "C")
    for need, test in ((max(0, 16 - pitchers), lambda p: p.role in ("SP", "RP")),
                       (max(0, 16 - hitters), lambda p: p.is_hitter),
                       (max(0, 2 - catchers), lambda p: p.pos == "C")):
        for p in [x for x in free_agents(lg) if test(x)][:need]:
            ask, _ = asking(lg, p)
            sign(lg, p, abbr, min(ask, 1.5), 1)


def manage_roster(lg: League, abbr: str) -> None:
    fill_depth(lg, abbr)
    auto_roster(lg, abbr)


def fix_roster(lg: League, abbr: str) -> None:
    """Repair an illegal user roster just enough to play (called if the user sims anyway)."""
    if roster_problems(lg, abbr):
        fill_depth(lg, abbr)
        auto_roster(lg, abbr)
        lg.log("Your active roster wasn't legal, so your staff reset it automatically.")
    validate_depth(lg, abbr)


def deadline_deals(lg: League, rng) -> None:  # noqa: ANN001
    ai_deadline_trades(lg, rng)
