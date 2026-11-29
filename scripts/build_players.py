"""Build game-ready players from data/players_raw.json.

    python scripts/build_players.py

Writes data/players.json (ratings, roles, estimated contracts). The game loads
this file when a new career starts, so the app never needs the network.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gm_game.models import Player  # noqa: E402
from gm_game.ratings import (DEF_BASE, LG, _rng, age_adjust, estimate_contract,  # noqa: E402
                             estimate_potential, overall, rates_from_lines, service_years,
                             shift_quality)

GAME_SEASON = 2027


def season_age(birth: str | None, fallback: int | None) -> int:
    if not birth:
        return (fallback or 27) + 1
    y, m, d = map(int, birth.split("-"))
    return GAME_SEASON - y - (1 if (m, d) > (6, 30) else 0)


def real_line(stats: list[dict], pitching: bool) -> str:
    best = None
    for ln in stats:
        if ln["group"] != ("pitching" if pitching else "hitting"):
            continue
        n = ln["stat"].get("battersFaced" if pitching else "plateAppearances") or 0
        key = (ln["year"], ln["sport"] == 1, n)
        if best is None or key > best[0]:
            best = (key, ln)
    if not best:
        return ""
    ln = best[1]
    st, lvl = ln["stat"], {1: "MLB", 11: "AAA", 12: "AA"}[ln["sport"]]
    if pitching:
        return f"{ln['year']} {lvl}: {st.get('era', '-')} ERA, {st.get('inningsPitched', '0')} IP, {st.get('strikeOuts', 0)} K"
    return f"{ln['year']} {lvl}: {st.get('avg', '-')}/{st.get('obp', '-')}/{st.get('slg', '-')}, {st.get('homeRuns', 0)} HR"


def build_one(raw: dict) -> Player | None:
    pid, pos = raw["id"], raw["pos"]
    age = season_age(raw.get("birth"), raw.get("age"))
    hit_lines = [s for s in raw["stats"] if s["group"] == "hitting"]
    pit_lines = [s for s in raw["stats"] if s["group"] == "pitching"]
    is_twp = pos == "TWP"
    is_p = pos in ("P", "SP", "RP") or is_twp

    p = Player(id=pid, name=raw["name"], age=age, pos=pos, bats=raw.get("bats") or "R",
               throws=raw.get("throws") or "R", org=raw["org"])
    rng = _rng(pid, "build")

    if is_p:
        rates, n = rates_from_lines(pit_lines, pitching=True)
        if n < 30:   # basically no track record: below-average arm
            rates = shift_quality(LG, -3.2, pitching=True)
        p.pit = age_adjust(rates, age, pitching=True)
        g = sum(int(s["stat"].get("gamesPlayed", 0) or 0) for s in pit_lines if s["year"] >= 2025)
        gs = sum(int(s["stat"].get("gamesStarted", 0) or 0) for s in pit_lines if s["year"] >= 2025)
        bf = sum(int(s["stat"].get("battersFaced", 0) or 0) for s in pit_lines if s["year"] >= 2025)
        starter = g > 0 and gs / g >= 0.5
        if starter:
            p.role = "SP"
            p.stamina = max(15.0, min(27.0, bf / g if g else 20.0))
        else:
            p.role = "RP"
            p.stamina = max(3.5, min(8.0, bf / g if g else 4.5))
    if not is_p or is_twp:
        rates, n = rates_from_lines(hit_lines, pitching=False)
        if n < 30:
            rates = shift_quality(LG, -3.2, pitching=False)
        p.bat = age_adjust(rates, age, pitching=False)
        if not is_p:
            p.role = "H"
        pa = sb = trip = 0
        for s in hit_lines:
            pa += s["stat"].get("plateAppearances", 0) or 0
            sb += s["stat"].get("stolenBases", 0) or 0
            trip += s["stat"].get("triples", 0) or 0
        spd = 50 + (((sb + 2 * trip) / pa) - 0.025) / 0.02 * 10 if pa > 50 else 45 + rng.randint(-5, 10)
        p.speed = int(max(25, min(80, spd - max(0, age - 29) * 1.5)))
        # No public fielding metric in the API: start from the position a club trusts
        # him to play, then adjust a little for age (range fades after ~30).
        base = DEF_BASE.get(pos, 0)
        mlb_pa = sum(s["stat"].get("plateAppearances", 0) or 0 for s in hit_lines if s["sport"] == 1)
        trusted = 3 if mlb_pa >= 600 and pos in ("C", "SS", "CF", "2B", "3B") else 0
        p.defense = int(max(25, min(75, 50 + base + trusted - max(0, age - 30) * 0.8
                                + rng.randint(-6, 6))))
    if is_twp:
        p.role = "TWP"
        p.stamina = max(18.0, p.stamina)

    p.level = raw["level"] if raw["level"] in ("AAA", "AA", "FA") else "AAA"
    if p.org == "FA":
        p.level = "FA"
    p.service = service_years(raw.get("debut"), GAME_SEASON)
    p.ovr = overall(p)
    p.pot = estimate_potential(p)
    p.contract = estimate_contract(p, GAME_SEASON)
    if p.org == "FA":
        p.contract.years = 0
    p.real = real_line(raw["stats"], pitching=(p.role in ("SP", "RP")))
    return p


def main() -> None:
    raw = json.loads((ROOT / "data" / "players_raw.json").read_text(encoding="utf-8"))
    out = []
    for r in raw["players"]:
        if r.get("age") and r["age"] > 44:
            continue
        p = build_one(r)
        if p:
            d = p.__dict__.copy()
            d["contract"] = p.contract.__dict__
            out.append(d)
    (ROOT / "data" / "players.json").write_text(
        json.dumps({"season": GAME_SEASON, "source": raw["source"], "players": out},
                   separators=(",", ":")), encoding="utf-8")
    print(f"Built {len(out)} players -> data/players.json")


if __name__ == "__main__":
    main()
