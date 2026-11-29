"""Download real MLB rosters, minor leaguers, free agents and stats.

Source: MLB's public Stats API (statsapi.mlb.com). Data is used for a
non-commercial, educational simulation. Run from the project root:

    python scripts/fetch_players.py

Writes data/players_raw.json. Then run scripts/build_players.py.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

API = "https://statsapi.mlb.com/api/v1"
SEASON = 2026
STAT_YEARS = (2024, 2025, 2026)
OUT = Path(__file__).resolve().parent.parent / "data" / "players_raw.json"
HEADERS = {"User-Agent": "mlb-gm-sim-educational/1.0"}


def get(path: str) -> dict:
    for attempt in range(4):
        try:
            req = urllib.request.Request(f"{API}{path}", headers=HEADERS)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - retry any network hiccup
            if attempt == 3:
                raise
            print(f"  retry {path[:60]}... ({e})")
            time.sleep(2 * (attempt + 1))
    return {}


def main() -> None:
    teams = get(f"/teams?sportId=1&season={SEASON}")["teams"]
    org_abbr = {t["id"]: t["abbreviation"].replace("AZ", "ARI") for t in teams}
    players: dict[int, dict] = {}

    # 1) MLB 40-man rosters
    for t in teams:
        roster = get(f"/teams/{t['id']}/roster?rosterType=40Man&season={SEASON}")["roster"]
        for r in roster:
            players[r["person"]["id"]] = {"org": org_abbr[t["id"]], "level": "40-man",
                                          "status": r["status"]["description"]}
        print(f"{org_abbr[t['id']]}: {len(roster)} on 40-man")
        time.sleep(0.15)

    # 2) Minor leaguers: everyone who played for AAA/AA affiliates in 2026
    affiliates: dict[int, tuple[str, str]] = {}
    for sport_id, level in ((11, "AAA"), (12, "AA")):
        for t in get(f"/teams?sportId={sport_id}&season={SEASON}")["teams"]:
            if t.get("parentOrgId") in org_abbr:
                affiliates[t["id"]] = (org_abbr[t["parentOrgId"]], level)
    minor_candidates: dict[int, tuple[str, str]] = {}
    for tid, (org, level) in affiliates.items():
        roster = get(f"/teams/{tid}/roster?rosterType=fullSeason&season={SEASON}").get("roster", [])
        for r in roster:
            pid = r["person"]["id"]
            if pid not in players:
                # prefer the higher level if a player appears at both
                if pid not in minor_candidates or level == "AAA":
                    minor_candidates[pid] = (org, level)
        time.sleep(0.15)
    print(f"{len(minor_candidates)} minor-league candidates")

    # 3) Free agents (unsigned only)
    fa = get(f"/people/freeAgents?season={SEASON}")["freeAgents"]
    for f in fa:
        if not f.get("newTeam", {}).get("id"):
            pid = f["player"]["id"]
            players.setdefault(pid, {"org": "FA", "level": "FA", "status": "Free agent",
                                     "fa_from": org_abbr.get(f.get("originalTeam", {}).get("id"), "")})
    print(f"{sum(p['org'] == 'FA' for p in players.values())} unsigned free agents")

    # 4) Bio + stats in bulk (MLB, AAA, AA lines separately)
    all_ids = list(players) + [p for p in minor_candidates if p not in players]
    people: dict[int, dict] = {}
    for i in range(0, len(all_ids), 120):
        chunk = ",".join(map(str, all_ids[i:i + 120]))
        base = get(f"/people?personIds={chunk}&hydrate=currentTeam")["people"]
        for p in base:
            people[p["id"]] = {
                "id": p["id"], "name": p["fullName"], "age": p.get("currentAge"),
                "birth": p.get("birthDate"), "pos": p["primaryPosition"]["abbreviation"],
                "bats": p.get("batSide", {}).get("code"), "throws": p.get("pitchHand", {}).get("code"),
                "debut": p.get("mlbDebutDate"), "active": p.get("active", True),
                "current_team": p.get("currentTeam", {}).get("id"),
                "current_parent": p.get("currentTeam", {}).get("parentOrgId"),
                "stats": [],
            }
        for sport_id in (1, 11, 12):
            hyd = (f"stats(group=%5Bhitting,pitching%5D,type=%5ByearByYear%5D,sportId={sport_id})")
            for p in get(f"/people?personIds={chunk}&hydrate={hyd}")["people"]:
                for g in p.get("stats", []):
                    grp = g["group"]["displayName"]
                    for s in g["splits"]:
                        yr = int(str(s["season"])[:4])
                        if yr in STAT_YEARS and "team" in s:  # skip multi-team totals
                            people[p["id"]]["stats"].append(
                                {"group": grp, "year": yr, "sport": sport_id, "stat": s["stat"]})
            time.sleep(0.15)
        print(f"  fetched {min(i + 120, len(all_ids))}/{len(all_ids)} players")

    # Keep minor leaguers still in the organization
    for pid, (org, level) in minor_candidates.items():
        p = people.get(pid)
        if not p or not p["active"]:
            continue
        parent = p["current_parent"] or p["current_team"]
        if parent in org_abbr and org_abbr[parent] == org:
            players[pid] = {"org": org, "level": level, "status": "Minors"}

    out = []
    for pid, meta in players.items():
        if pid in people:
            out.append({**people[pid], **meta})
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"season": SEASON, "source": "statsapi.mlb.com",
                               "players": out}), encoding="utf-8")
    print(f"Wrote {len(out)} players to {OUT}")


if __name__ == "__main__":
    main()
