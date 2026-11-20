#!/usr/bin/env python3
"""Spotify listening progress for the fintech podcasts in ../sources.json.

  listened.py --since 2026-11-13 [--until 2026-11-20] [--json]

Thin wrapper around the methodology map's spotify.py (same Keychain login, same thresholds:
finished >= 80%, partly heard 10-80%). Uses each podcast's `spotify_ids`, falling back to a search
by its `spotify` name. If it says "Not connected", Julio runs:
  python3 .claude/skills/update-methodology/scripts/spotify.py auth
"""
import argparse, datetime as dt, json, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parent / "update-methodology" / "scripts"))
import spotify  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=dt.date.fromisoformat, required=True)
    ap.add_argument("--until", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = json.loads((SKILL / "sources.json").read_text())
    shows = {p["name"]: (p.get("spotify_ids") or p["spotify"]) for p in cfg["podcasts"]}
    rows = spotify.listened(a.since, a.until, shows)
    if a.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    for group in ("finished", "partial", "not started"):
        g = [r for r in rows if r["group"] == group]
        print(f"\n{group.upper()} on Spotify ({len(g)})")
        for r in g:
            print(f"  {r['date']}  {int(r['progress'] * 100):>3}%  {r['show']}: {r['title'][:80]}")


if __name__ == "__main__":
    main()
