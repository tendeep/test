#!/usr/bin/env python3
"""Render smoke test (Playwright): serve the repo over http and check
the rankings table, the Top 100 table, and roster sorting on a team
page in a real browser — for the men's section and the women's
section — plus the Men | Women switcher links and click-through."""
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8077"
failures = []


def check_section(page, prefix, rows_expected, label):
    # state="attached": the rankings JS paginates by hiding rows, so
    # the first row in DOM order is legitimately not visible.
    page.goto(BASE + "/" + prefix + "index.html")
    page.wait_for_selector("#rankings tbody tr", state="attached")
    n = page.locator("#rankings tbody tr").count()
    if n != rows_expected:
        failures.append(f"{label} index rankings rows: {n} != "
                        f"{rows_expected}")

    page.goto(BASE + "/" + prefix + "players.html")
    page.wait_for_selector("table tbody tr", state="attached")
    n = page.locator("table tbody tr").count()
    if n != 100:
        failures.append(f"{label} players rows: {n} != 100")

    page.goto(BASE + "/" + prefix + "teams/illinois.html")
    page.wait_for_selector("#roster tbody tr", state="attached")
    n = page.locator("#roster tbody tr").count()
    if n == 0:
        failures.append(f"{label} Illinois roster has no rows")
    page.locator("#roster th", has_text="Possessions").click()
    vals = page.locator(
        "#roster tbody tr td:nth-child(4)").all_inner_texts()
    nums = [int(v.replace(",", "").strip()) for v in vals]
    if nums != sorted(nums, reverse=True):
        failures.append(
            f"{label} roster not in descending possessions order "
            f"after clicking the Possessions header: {nums[:5]}...")


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()

    check_section(page, "", 365, "men's")
    check_section(page, "women/", 363, "women's")

    # Switcher: men's rankings links to the women's rankings with Men
    # active; clicking through lands on the women's rankings with
    # Women active and a working link back.
    page.goto(BASE + "/index.html")
    sw = page.locator(".switcher")
    if sw.locator(".seg.on").inner_text() != "Men":
        failures.append("men's index: switcher active side is not Men")
    href = sw.locator("a.seg").get_attribute("href")
    if href != "women/index.html":
        failures.append(f"men's index: switcher link href {href} != "
                        f"women/index.html")
    sw.locator("a.seg").click()
    page.wait_for_selector("#rankings tbody tr", state="attached")
    if not page.url.endswith("/women/index.html"):
        failures.append(f"switcher click-through landed on {page.url}")
    sw = page.locator(".switcher")
    if sw.locator(".seg.on").inner_text() != "Women":
        failures.append("women's index: switcher active side is not "
                        "Women")
    href = sw.locator("a.seg").get_attribute("href")
    if href != "../index.html":
        failures.append(f"women's index: switcher link href {href} "
                        f"!= ../index.html")

    browser.close()

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("OK: 365 men's + 363 women's rankings rows, 100 player rows in "
      "each section, rosters sort by possessions, switcher links and "
      "click-through work.")
