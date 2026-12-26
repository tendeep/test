#!/usr/bin/env python3
"""Internal link check: every relative href/src in the generated HTML
must resolve to an existing file in the repo."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
ATTR = re.compile(r'(?:href|src)="([^"]+)"')

broken = []
checked = 0
for dirpath, _dirs, files in os.walk(ROOT):
    if ".git" in dirpath or "site-data" in dirpath:
        continue
    for fn in files:
        if not fn.endswith(".html"):
            continue
        path = os.path.join(dirpath, fn)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        for ref in ATTR.findall(content):
            if ref.startswith(("http://", "https://", "//", "mailto:",
                               "tel:", "#", "data:")):
                continue
            target = ref.split("#")[0].split("?")[0]
            if not target:
                continue
            checked += 1
            resolved = os.path.normpath(
                os.path.join(os.path.dirname(path), target))
            if not os.path.exists(resolved):
                broken.append(
                    f"{os.path.relpath(path, ROOT)}: {ref}")

if broken:
    for b in broken:
        print("BROKEN:", b)
    sys.exit(1)
print(f"OK: {checked} relative links resolve.")
