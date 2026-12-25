#!/usr/bin/env python3
"""Render smoke test (Playwright): serve the repo over http and check
the rankings table, the Top 100 table, and roster sorting on a team
page in a real browser."""
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8077"
failures = []

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()

    # state="attached": the rankings JS paginates by hiding rows, so
    # the first row in DOM order is legitimately not visible.
    page.goto(BASE + "/index.html")
    page.wait_for_selector("#rankings tbody tr", state="attached")
    n = page.locator("#rankings tbody tr").count()
    if n != 365:
        failures.append(f"index rankings rows: {n} != 365")

    page.goto(BASE + "/players.html")
    page.wait_for_selector("table tbody tr", state="attached")
    n = page.locator("table tbody tr").count()
    if n != 100:
        failures.append(f"players rows: {n} != 100")

    page.goto(BASE + "/teams/illinois.html")
    page.wait_for_selector("#roster tbody tr", state="attached")
    n = page.locator("#roster tbody tr").count()
    if n == 0:
        failures.append("Illinois roster has no rows")
    page.locator("#roster th", has_text="Possessions").click()
    vals = page.locator(
        "#roster tbody tr td:nth-child(4)").all_inner_texts()
    nums = [int(v.replace(",", "").strip()) for v in vals]
    if nums != sorted(nums, reverse=True):
        failures.append(
            f"roster not in descending possessions order after "
            f"clicking the Possessions header: {nums[:5]}...")

    browser.close()

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("OK: 365 rankings rows, 100 player rows, roster sorts by "
      "possessions.")
