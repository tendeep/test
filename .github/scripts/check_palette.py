#!/usr/bin/env python3
"""Palette check: hex colors in the site's CSS must come from the
locked Ten Deep brand palette (brand sheet, locked 2026-12-24):
Deep Violet #5B2D90, Ink #141414, Chalk #F7F5F0, White #FFFFFF.

Three warm neutrals that shipped in the original stylesheet are also
allowed — they are chalk/ink derivatives used for hairlines, muted
text, and row hover, and predate this check: #DDD8CF (line),
#5A564E (muted), #F1EDE4 (hover). Any other hex color fails.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
ALLOWED = {
    "#5B2D90", "#141414", "#F7F5F0", "#FFFFFF",  # locked palette
    "#DDD8CF", "#5A564E", "#F1EDE4",             # shipped neutrals
}
HEX = re.compile(r"#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")


def norm(h):
    h = h.upper()
    if len(h) == 4:  # #RGB -> #RRGGBB
        h = "#" + "".join(c * 2 for c in h[1:])
    if len(h) == 9:  # #RRGGBBAA -> #RRGGBB
        h = h[:7]
    return h


bad = []
for css in glob.glob(os.path.join(ROOT, "**", "*.css"), recursive=True):
    if ".git" in css:
        continue
    with open(css, encoding="utf-8") as f:
        for m in HEX.findall(f.read()):
            if norm(m) not in ALLOWED:
                bad.append(f"{os.path.relpath(css, ROOT)}: {m}")

if bad:
    for b in bad:
        print("OFF-PALETTE:", b)
    sys.exit(1)
print("OK: all CSS hex colors are in the locked palette "
      "(plus the three shipped neutrals).")
