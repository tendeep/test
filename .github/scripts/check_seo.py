#!/usr/bin/env python3
"""SEO + Torvik link check, for both sections (men's at the root,
women's under women/):
- every generated page has a non-empty <title>, a meta description,
  a canonical link, exactly one <h1>, and the Men | Women switcher
  with exactly one active side; page titles are unique site-wide;
- sitemap.xml lists every page, including all team pages of both
  sections, at tendeep.net URLs;
- every rankings row's Torvik cell links to that team's
  barttorvik.com team page (men: /team.php, women: /ncaaw/team.php;
  new tab, rel=noopener).
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
failures = []

SECTIONS = [
    {"prefix": "", "rows": 365,
     "torvik": "https://barttorvik.com/team.php?team="},
    {"prefix": "women/", "rows": 363,
     "torvik": "https://barttorvik.com/ncaaw/team.php?team="},
]

pages = []
for s in SECTIONS:
    pages += [os.path.join(ROOT, s["prefix"] + f) for f in
              ("index.html", "players.html", "gaps.html", "about.html")]
    pages += sorted(glob.glob(os.path.join(
        ROOT, s["prefix"] + "teams", "*.html")))

titles = {}
for path in pages:
    with open(path, encoding="utf-8") as f:
        h = f.read()
    rel = os.path.relpath(path, ROOT)
    m = re.search(r"<title>([^<]+)</title>", h)
    if not m or not m.group(1).strip():
        failures.append(f"{rel}: missing/empty <title>")
    else:
        t = m.group(1).strip()
        if t in titles:
            failures.append(f"{rel}: duplicate <title> also on "
                            f"{titles[t]}")
        titles[t] = rel
    if 'name="description"' not in h:
        failures.append(f"{rel}: missing meta description")
    if 'rel="canonical"' not in h:
        failures.append(f"{rel}: missing canonical link")
    if h.count("<h1") != 1:
        failures.append(f"{rel}: expected exactly one <h1>, "
                        f"found {h.count('<h1')}")
    if 'class="switcher"' not in h or h.count('class="seg on"') != 1:
        failures.append(f"{rel}: Men | Women switcher missing or "
                        f"active side not marked exactly once")
    # Logo links: header lockup and footer mark both link home (the
    # aria-label marks the two logo links).
    if h.count('aria-label="Ten Deep — home"') != 2:
        failures.append(f"{rel}: expected header + footer logo links "
                        f"to the home page")
    if 'href="mailto:info@tendeep.net"' not in h:
        failures.append(f"{rel}: missing info@tendeep.net contact link")
    # Footer nav: the section menu repeated as one quiet line, plus
    # the other section's link and a Contact mailto link.
    m = re.search(r'<p class="footer-nav">(.*?)</p>', h, re.S)
    if not m:
        failures.append(f"{rel}: missing footer nav line")
    else:
        fn = m.group(1)
        for needle in ("Rankings", "Top 100 Players", "The Gap",
                       "About"):
            if needle not in fn:
                failures.append(f"{rel}: footer nav lacks {needle}")
        if '<a href="mailto:info@tendeep.net">Contact</a>' not in fn:
            failures.append(f"{rel}: footer nav lacks the Contact "
                            f"mailto link")
        if ">Women<" not in fn and ">Men<" not in fn:
            failures.append(f"{rel}: footer nav lacks the other "
                            f"section's link")
    # The standalone footer "Contact: info@tendeep.net" line is gone;
    # the footer carries contact only through the nav's Contact link.
    # Scoped to the footer: the About pages keep their own Contact
    # section in the page body.
    fm = re.search(r'<footer class="site-footer">(.*?)</footer>',
                   h, re.S)
    if fm and "<p>Contact:" in fm.group(1):
        failures.append(f"{rel}: footer still has the standalone "
                        f"Contact line")

sitemap_path = os.path.join(ROOT, "sitemap.xml")
if not os.path.exists(sitemap_path):
    failures.append("sitemap.xml missing")
    locs = set()
else:
    with open(sitemap_path, encoding="utf-8") as f:
        locs = set(re.findall(r"<loc>([^<]+)</loc>", f.read()))
for path in pages:
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    if rel in ("index.html", "women/index.html"):
        url = "https://tendeep.net/" + rel[:-len("index.html")]
    else:
        url = "https://tendeep.net/" + rel
    if url not in locs:
        failures.append(f"sitemap.xml missing {url}")
if len(locs) != len(pages):
    failures.append(f"sitemap.xml has {len(locs)} URLs, "
                    f"expected {len(pages)}")

for s in SECTIONS:
    with open(os.path.join(ROOT, s["prefix"] + "index.html"),
              encoding="utf-8") as f:
        idx = f.read()
    rows = re.findall(r'<tr data-rank=".*?</tr>', idx, re.S)
    if len(rows) != s["rows"]:
        failures.append(f"{s['prefix']}rankings rows found: "
                        f"{len(rows)} != {s['rows']}")
    for r in rows:
        if (f'href="{s["torvik"]}' not in r
                or 'rel="noopener"' not in r):
            failures.append(f"{s['prefix']}rankings row lacks a "
                            f"Torvik team link: {r[:80]}...")
            break

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print(f"OK: {len(pages)} pages carry title/description/canonical and "
      f"one h1; titles unique; switcher on every page; sitemap lists "
      f"all {len(locs)}; every rankings row links to barttorvik.com.")
