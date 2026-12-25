#!/usr/bin/env python3
"""SEO + Torvik link check:
- every generated page has a non-empty <title>, a meta description,
  and a canonical link;
- sitemap.xml lists every page, including all team pages, at
  tendeep.net URLs;
- every rankings row's Torvik cell links to that team's
  barttorvik.com team page (new tab, rel=noopener).
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
failures = []

pages = [os.path.join(ROOT, f) for f in
         ("index.html", "players.html", "gaps.html", "about.html")]
pages += sorted(glob.glob(os.path.join(ROOT, "teams", "*.html")))

for path in pages:
    with open(path, encoding="utf-8") as f:
        h = f.read()
    rel = os.path.relpath(path, ROOT)
    m = re.search(r"<title>([^<]+)</title>", h)
    if not m or not m.group(1).strip():
        failures.append(f"{rel}: missing/empty <title>")
    if 'name="description"' not in h:
        failures.append(f"{rel}: missing meta description")
    if 'rel="canonical"' not in h:
        failures.append(f"{rel}: missing canonical link")
    if h.count("<h1") != 1:
        failures.append(f"{rel}: expected exactly one <h1>, "
                        f"found {h.count('<h1')}")

sitemap_path = os.path.join(ROOT, "sitemap.xml")
if not os.path.exists(sitemap_path):
    failures.append("sitemap.xml missing")
    locs = set()
else:
    with open(sitemap_path, encoding="utf-8") as f:
        locs = set(re.findall(r"<loc>([^<]+)</loc>", f.read()))
for path in pages:
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    url = "https://tendeep.net/" + ("" if rel == "index.html" else rel)
    if url not in locs:
        failures.append(f"sitemap.xml missing {url}")
if len(locs) != len(pages):
    failures.append(f"sitemap.xml has {len(locs)} URLs, "
                    f"expected {len(pages)}")

with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
    idx = f.read()
rows = re.findall(r'<tr data-rank=".*?</tr>', idx, re.S)
if len(rows) != 365:
    failures.append(f"rankings rows found: {len(rows)} != 365")
for r in rows:
    if ('href="https://barttorvik.com/team.php?team=' not in r
            or 'rel="noopener"' not in r):
        failures.append(f"rankings row lacks a Torvik team link: "
                        f"{r[:80]}...")
        break

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print(f"OK: {len(pages)} pages carry title/description/canonical and "
      f"one h1; sitemap lists all {len(locs)}; every rankings row "
      f"links to barttorvik.com.")
