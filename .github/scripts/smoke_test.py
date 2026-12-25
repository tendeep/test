#!/usr/bin/env python3
"""Render smoke test (Playwright): serve the repo over http and check
the rankings table, the Top 100 table, and roster sorting on a team
page in a real browser — for the men's section and the women's
section — plus the Men | Women switcher links and click-through.
A second pass emulates dark color-scheme and a phone viewport over
representative pages: no horizontal page overflow, the switcher sits
above the nav, and the footer carries its logo link, footer nav and
contact link."""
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

    # Second pass: dark color-scheme (desktop) and phone viewport.
    # Representative pages: home/rankings, a team page, women's
    # rankings. Assert no horizontal page overflow, the switcher is
    # above the nav, and the footer logo link, footer nav and
    # contact link are all present.
    rep_pages = ["index.html", "teams/illinois.html", "women/index.html"]
    for label, ctx_kwargs, dark in (
            ("dark", {"viewport": {"width": 1280, "height": 900},
                      "color_scheme": "dark"}, True),
            ("mobile", {"viewport": {"width": 390, "height": 844}},
             False)):
        ctx = browser.new_context(**ctx_kwargs)
        p2 = ctx.new_page()
        for rel in rep_pages:
            p2.goto(BASE + "/" + rel)
            p2.wait_for_load_state("networkidle")
            ov = p2.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth")
            if ov > 0:
                failures.append(f"{label} {rel}: horizontal page "
                                f"overflow +{ov}px")
            if p2.locator('.site-footer a[aria-label="Ten Deep — home"]'
                          ).count() != 1:
                failures.append(f"{label} {rel}: footer logo link "
                                f"missing")
            if p2.locator('.site-footer a[href="mailto:info@tendeep.net"]'
                          ).count() == 0:
                failures.append(f"{label} {rel}: footer contact link "
                                f"missing")
            if p2.locator(".site-footer .footer-nav a").count() < 6:
                failures.append(f"{label} {rel}: footer nav missing "
                                f"or incomplete")
            swb = p2.locator(".switcher").bounding_box()
            nvb = p2.locator(".site-nav").bounding_box()
            if not (swb and nvb and swb["y"] < nvb["y"]):
                failures.append(f"{label} {rel}: switcher is not "
                                f"above the nav")
            if dark:
                bg = p2.evaluate(
                    "getComputedStyle(document.body).backgroundColor")
                if bg != "rgb(20, 20, 20)":
                    failures.append(f"dark {rel}: body background is "
                                    f"{bg}, expected Ink rgb(20, 20, 20)")
                src = p2.evaluate(
                    "document.querySelector('.site-header .lockup')"
                    ".currentSrc")
                if "lockup-horizontal-white" not in src:
                    failures.append(f"dark {rel}: header lockup did "
                                    f"not swap to the white variant")
        ctx.close()

    browser.close()

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("OK: 365 men's + 363 women's rankings rows, 100 player rows in "
      "each section, rosters sort by possessions, switcher links and "
      "click-through work; dark-scheme and mobile passes show no "
      "page overflow, switcher above nav, footer logo/nav/contact "
      "links present.")
