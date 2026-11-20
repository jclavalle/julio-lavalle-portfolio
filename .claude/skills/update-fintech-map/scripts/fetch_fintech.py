#!/usr/bin/env python3
"""Weekly discovery for the LatAm fintech map.

Usage:
  fetch_fintech.py                      # new items since the last run (or the last 7 days)
  fetch_fintech.py --since 2026-11-13   # new items from a given date (inclusive)
  fetch_fintech.py --dry-run            # same, but don't record this run as the last one

Reads ../sources.json (podcasts, article feeds, topics). Every topic weighs the same: an item's
score is how many topics it touches, plus 1 if it is about Latin America. Picks the top podcast
episodes and articles for the week, lists the rest as "Also new", and writes digest.md and
manifest.json to .fintech-inbox/<today>/ (gitignored). Items already in
.fintech-inbox/reviewed.txt are skipped.
"""
import argparse, datetime as dt, html, json, re, sys, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[2]
INBOX = ROOT / ".fintech-inbox"
UA = {"User-Agent": "Mozilla/5.0 (fintech-map weekly fetch)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()


def local(tag):
    return tag.rsplit("}", 1)[-1]


def child_text(el, *names):
    for c in el:
        if local(c.tag) in names and (c.text or "").strip():
            return c.text.strip()
    return ""


def parse_date(s):
    if not s:
        return None
    try:
        return parsedate_to_datetime(s).date()
    except Exception:
        pass
    try:
        return dt.date.fromisoformat(s[:10])
    except Exception:
        return None


def minutes(s):
    if not s:
        return None
    try:
        parts = [int(float(p)) for p in s.strip().split(":")]
    except ValueError:
        return None
    secs = 0
    for p in parts:
        secs = secs * 60 + p
    return round(secs / 60) if len(parts) > 1 else round(parts[0] / 60)


def clean(s, n=1500):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def parse_feed(raw):
    """Items from RSS 2.0, RSS 1.0 (RDF) or Atom, as dicts."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:  # some feeds ship bare '&' or control characters; repair and retry once
        txt = raw.decode("utf-8", "replace")
        txt = re.sub(r"&(?!#?\w+;)", "&amp;", txt)
        txt = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", txt)
        root = ET.fromstring(txt.encode())
    items = [e for e in root.iter() if local(e.tag) in ("item", "entry")]
    out = []
    for it in items:
        link = child_text(it, "link")
        if not link:
            for c in it:
                if local(c.tag) == "link" and c.get("href") and c.get("rel", "alternate") == "alternate":
                    link = c.get("href")
                    break
        enc = next((c.get("url") for c in it if local(c.tag) == "enclosure"), None)
        out.append({
            "title": clean(child_text(it, "title"), 300),
            "url": link or enc or child_text(it, "guid"),
            "date": parse_date(child_text(it, "pubDate", "published", "updated", "date")),
            "desc": clean(child_text(it, "summary", "description", "encoded", "content")),
            "min": minutes(child_text(it, "duration")),
        })
    return out


def compile_terms(terms):
    """Whole words, or prefixes when the term ends in '*'. Capitalised terms (names, acronyms)
    match case-sensitively, or in all caps; lowercase terms ignore case."""
    pats = []
    for t in terms:
        prefix = t.endswith("*")
        t = t.rstrip("*")
        esc = re.escape(t)
        end = "" if prefix else r"(?!\w)"
        if t[0].isupper():
            pats.append(re.compile(r"(?<!\w)(?:%s|%s)%s" % (esc, re.escape(t.upper()), end)))
        else:
            pats.append(re.compile(r"(?<!\w)%s%s" % (esc, end), re.I))
    return pats


def score(item, topics, latam):
    text = item["title"] + " " + item["desc"]
    hit = [name for name, pats in topics.items() if any(p.search(text) for p in pats)]
    is_latam = any(p.search(text) for p in latam)
    return hit, is_latam, len(hit) + (1 if is_latam else 0)


def rank_key(x):
    return (-x["score"], -int(x["latam"]), -(x["date"] or dt.date.min).toordinal())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=dt.date.fromisoformat)
    ap.add_argument("--until", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    cfg = json.loads((SKILL / "sources.json").read_text())
    topics = {k: compile_terms(v) for k, v in cfg["topics"].items()}
    latam = compile_terms(cfg["latam_terms"])
    picks_cfg = cfg["weekly_picks"]

    INBOX.mkdir(exist_ok=True)
    last_file = INBOX / "last_run.txt"
    since = a.since or (dt.date.fromisoformat(last_file.read_text().strip()) if last_file.exists()
                        else a.until - dt.timedelta(days=7))
    reviewed_file = INBOX / "reviewed.txt"
    reviewed = set(reviewed_file.read_text().split()) if reviewed_file.exists() else set()
    print(f"Discovering {since} → {a.until}")

    episodes, articles, failures, hidden = [], [], [], 0
    for kind, sources in (("podcast", cfg["podcasts"]), ("article", cfg["feeds"])):
        for src in sources:
            try:
                items = parse_feed(get(src["feed" if kind == "podcast" else "url"]))
            except Exception as e:
                failures.append(f"{src['name']}: {e}")
                continue
            for it in items:
                if not it["date"] or not (since <= it["date"] <= a.until) or it["url"] in reviewed:
                    continue
                hit, is_latam, sc = score(it, topics, latam)
                if kind == "article" and ((src.get("require_match") and not hit) or (src.get("require_latam") and not is_latam)):
                    hidden += 1
                    continue
                row = dict(it, source=src["name"], kind=kind, topics=hit, latam=is_latam, score=sc,
                           region=src.get("region"), lang=src.get("lang"), spotify=src.get("spotify"))
                (episodes if kind == "podcast" else articles).append(row)

    episodes.sort(key=rank_key)
    articles.sort(key=rank_key)
    pick_eps = episodes[:picks_cfg["podcasts"]]
    pick_arts, per_source = [], {}
    for x in articles:
        if len(pick_arts) >= picks_cfg["articles"]:
            break
        if x["score"] and per_source.get(x["source"], 0) < picks_cfg["max_articles_per_source"]:
            pick_arts.append(x)
            per_source[x["source"]] = per_source.get(x["source"], 0) + 1
    for x in pick_eps + pick_arts:
        x["pick"] = True
    also_eps = [x for x in episodes if not x.get("pick")]
    also_arts = [x for x in articles if not x.get("pick") and x["score"]]
    unmatched = sum(1 for x in articles if not x["score"])

    def line(x):
        d = x["date"].strftime("%d %b")
        mins = f" ({x['min']} min)" if x.get("min") else ""
        labels = x["topics"] + (["LatAm"] if x["latam"] else [])
        tags = f" · _{', '.join(labels)}_" if labels else ""
        return f"- {d} · **{x['source']}** · [{x['title']}]({x['url']}){mins}{tags}"

    out = INBOX / a.until.isoformat()
    out.mkdir(exist_ok=True)
    md = [f"# LatAm fintech · {since:%d %b} → {a.until:%d %b %Y}", "",
          f"{len(episodes)} new episodes, {len(articles)} new articles "
          f"({len(also_arts) + len(pick_arts)} on your topics).", "",
          f"## Picks: podcasts ({len(pick_eps)})"] + [line(x) for x in pick_eps] + \
         ["", f"## Picks: articles ({len(pick_arts)})"] + [line(x) for x in pick_arts] + \
         ["", f"## Also new: podcasts ({len(also_eps)})"] + [line(x) for x in also_eps] + \
         ["", f"## Also new: articles on your topics ({len(also_arts)})"] + [line(x) for x in also_arts] + \
         ["", f"_{unmatched} articles matched no topic and {hidden} items from broad outlets were filtered out._"]
    if failures:
        md += ["", "## Feeds that failed"] + [f"- {f}" for f in failures]
    (out / "digest.md").write_text("\n".join(md) + "\n")
    manifest = [dict(x, date=x["date"].isoformat()) for x in episodes + articles]
    (out / "manifest.json").write_text(json.dumps({"since": since.isoformat(), "until": a.until.isoformat(),
                                                    "items": manifest, "failures": failures},
                                                   indent=2, ensure_ascii=False))
    if not a.dry_run:
        last_file.write_text(a.until.isoformat())
    print(f"since={since.isoformat()}")
    print(f"{len(episodes)} episodes, {len(articles)} articles, {len(failures)} failed feeds → {out}/digest.md")
    for f in failures:
        print("FAIL", f)


if __name__ == "__main__":
    sys.exit(main())
