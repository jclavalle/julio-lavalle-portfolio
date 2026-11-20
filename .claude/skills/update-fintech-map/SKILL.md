---
name: update-fintech-map
description: Weekly update of Julio's LatAm fintech map (content/drafts/fintech-map.json, not on the site yet). Use when Julio asks to update the fintech map, process fintech podcasts or articles he sends, review the weekly fintech digest, change fintech sources or topics, or when the Sunday fintech scheduled run fires.
---

# Update the LatAm fintech map

This is the fintech twin of `update-methodology`, with the same rules. You find and draft; **he decides**. The map only uses sources Julio actually went through. Every update is **additive**.

Scripts live in `scripts/` next to this file. Run them from the repo root. Sources, topics and weekly pick counts live in `sources.json`; edit that file to add a feed, a podcast or a keyword.

**Topics.** All ten weigh the same; there is no priority tier:
- SME ERP
- BFM (business financial management)
- e-invoicing and tax compliance
- payments and collections
- retail POS
- embedded credit
- Pix/UPI
- credit and neobanks
- Open Finance and regulation
- stablecoins and crypto rails

Latin America is the focus, so a LatAm mention adds +1 to an item's score.

**Language.** Write summaries in English. Keep titles in their original language.

## 1. Discover the week

`python3 .claude/skills/update-fintech-map/scripts/fetch_fintech.py`

- **What it pulls:** new episodes from the 9 podcasts and new items from the article feeds, since the last run (default: the last 7 days). Use `--since` to override and `--dry-run` to leave the last-run date alone.
- **Where it writes:** `.fintech-inbox/<today>/digest.md` and `manifest.json`. `.fintech-inbox/` is gitignored; never commit it.
- **What the digest holds:**
  - **Picks:** 2 podcast episodes plus 5 articles (at most 2 per outlet), ranked by how many topics they touch, then LatAm, then recency
  - **Also new:** every other episode, and the articles that match a topic or mention LatAm
  - **Feeds that failed:** list them for Julio; don't silently drop them
- Items already in `.fintech-inbox/reviewed.txt` are skipped.

Keyword matching is a rough first filter. Before showing the picks, read the titles and descriptions. If a pick is clearly off-topic, swap it for a better item from "Also new" and say so in one line. For example, a politics op-ed can match on a single word.

## 2. Check Spotify and ask what he went through

`python3 .claude/skills/update-fintech-map/scripts/listened.py --since <since date printed by step 1> --json`

- It uses the same Spotify login as the AI map, from the Keychain. If it prints "Not connected", ask Julio to run `python3 .claude/skills/update-methodology/scripts/spotify.py auth`.
- Some shows exist several times on Spotify; `spotify_ids` in `sources.json` lists every copy. If a show stops matching, find its IDs again.
- Match episodes to the digest by date (±1 day) and title.

Present, in this order:
1. **Finished on Spotify** (≥80%): used without asking.
2. **Partly heard** (10–80%), with the percentage: ask him to confirm or drop each one.
3. **This week's picks:** the 2 episodes plus 5 articles. Each line has date, source, original title, a one-line English summary, its topics and the link.
4. **Also new:** one line each, so he can add anything he went through.

Then ask which articles he read, and whether he has others (newsletters, X threads, papers) to add.

Read nothing in depth until he answers. Sources he doesn't confirm are dropped (still log them in `reviewed.txt` at the end).

## 3. Read and draft candidate signals

Read `content/drafts/fintech-map.json` first. Then read each confirmed source:

- **Articles:** fetch the full text with WebFetch, or the built-in browser if paywalled. If he has access, he can paste it.
- **Podcasts:** most of these shows publish no transcript.
  - Use the show notes in `manifest.json`.
  - If the episode is on YouTube, `youtube_transcript_api` can pull captions (see `update-methodology/scripts/fetch_sources.py` for how).
  - Otherwise ask Julio for 2–3 takeaways of his own. Never invent what was said.

A signal earns a candidate slot when it:
- changes a decision someone building fintech products in LatAm would make, and fits one of the ten topics;
- has a named person or source and a primary link;
- is not already on the map. If it only reinforces an existing signal, propose a status change instead: emerging `m` → converging `c` when several independent sources agree.

Present one table per topic: #, signal (`Title — Person or source`, date), why it matters (one plain English sentence), and a recommendation: ✅ keep, 🤔 maybe, ✂️ cut. Flag tensions with existing signals; don't hide them. Brazil vs Mexico differences are worth calling out.

**Stop and wait for Julio's decisions.** Unmentioned 🤔 items stay out.

## 4. Apply the approved changes

Append one entry to `updates` in `content/drafts/fintech-map.json` and set `snapshot` to `"Snapshot · <D Mon YYYY>"`. Never edit earlier entries.

```json
{
  "date": "2026-11-22",
  "signals": [
    {
      "name": "Short title — Person or source",
      "topic": "E-invoicing and tax compliance",
      "status": "m",
      "when": "Nov 2026",
      "region": "Brazil",
      "note": "One or two plain sentences in Julio's voice, under ~140 characters.",
      "source": { "type": "Podcast | Article | Paper | Newsletter", "cite": "Let’s Money, 11 Nov 2026: <original title>", "url": "https://..." }
    }
  ],
  "status_changes": [{ "name": "...", "from": "m", "to": "c", "why": "..." }]
}
```

Validate the file afterwards: `python3 -m json.tool content/drafts/fintech-map.json > /dev/null`.

## 5. Ship (only with his OK)

- Commit only `content/drafts/fintech-map.json`, with a message like `Fintech map snapshot · <D Mon YYYY>`. Push only when he says to. This file is not rendered on the site yet, so pushing changes nothing visible.
- Append every URL reviewed in this run (used or not) to `.fintech-inbox/reviewed.txt`.

## Listening pool page

Julio's private overview of the 9 podcasts (cadence, length, latest episodes, Spotify links): https://claude.ai/artifact/Lc2YZuHm6ZY7XbMyAXB7q5. When a podcast is added to or removed from `sources.json`, offer to update that page too.

## Scheduled run (Sundays, after the AI map run)

Nobody is watching when it starts.

1. Do step 1 and the Spotify check from step 2.
2. End with these groups: finished, partly heard (with %), this week's picks (2 episodes plus 5 articles with English one-liners), and also new. Ask him to confirm the partly heard ones and tell you which articles he read.
3. Send one phone notification with `PushNotification`, for example: "Fintech map: 2 picks + 5 articles ready, 1 episode finished on Spotify. Reply in the Sunday fintech session."

Do not read sources in depth or draft signals until he replies. Do not edit `content/drafts/fintech-map.json`, commit or push until he approves.
