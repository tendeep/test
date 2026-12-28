#!/usr/bin/env python3
"""Ten Deep — static site generator.

Reads site-data/ (men's) and site-data-women/ (women's) — each with
meta.json, teams.json, players.json, gaps.json, lineups.json — and
emits the static site at the repo root: the men's edition at the root
(the default) and the women's edition under women/, each with
index.html, players.html, gaps.html, about.html, teams/<slug>.html
and data/ downloads. A Men | Women switcher sits in the header of
every page. Plain static HTML/CSS/JS, no dependencies beyond the
Python standard library.

Brand: locked 2026-12-24 — Deep Violet #5B2D90 (accent only),
Ink #141414, Chalk #F7F5F0, White. See assets/style.css.
"""
import html
import json
import os
import re
import shutil
from datetime import date, datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "site-data")
WOMEN_DATA_DIR = os.path.join(ROOT, "site-data-women")
OUT_TEAMS = os.path.join(ROOT, "teams")
CT = ZoneInfo("America/Chicago")

TOP100_MIN_POSSESSIONS = 250
GAP_TABLE_ROWS = 25


def load(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def esc(s):
    return html.escape(str(s), quote=True)


def slugify(name):
    s = name.lower()
    s = s.replace("&", " and ")
    s = s.replace("'", "").replace(".", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def fmt_rating(x):
    """Ratings always show one decimal, signed (brand sheet §4)."""
    return f"{x:+.1f}"


def fmt_int(n):
    return f"{n:,}"


def long_date(iso):
    d = date.fromisoformat(iso)
    return d.strftime("%B %-d, %Y")


def load_section(data_dir):
    def ld(name):
        with open(os.path.join(data_dir, name), encoding="utf-8") as f:
            return json.load(f)
    return {"meta": ld("meta.json"), "teams": ld("teams.json"),
            "players": ld("players.json"), "gaps": ld("gaps.json"),
            "lineups": ld("lineups.json"), "clutch": ld("clutch.json"),
            "trends": ld("trends.json"), "scouting": ld("scouting.json")}


MEN_CFG = {"section": "men", "gender": "Men's", "lower": "men's",
           "poss": "his", "path": "", "out": "",
           "players_title": "Ten Deep — Top 100 Players",
           "gaps_title": "Ten Deep — The Gap",
           "team_word": "", "team_lower": ""}
WOMEN_CFG = {"section": "women", "gender": "Women's", "lower": "women's",
             "poss": "her", "path": "women/", "out": "women",
             "players_title": "Ten Deep — Women's Top 100 Players",
             "gaps_title": "Ten Deep — The Gap (Women's)",
             "team_word": "Women's ", "team_lower": "women's "}

SECTIONS = {}  # section name -> {"slugs": ..., "teams": set(...)}
CFG = MEN_CFG
SECTION_PATH = ""
OUT_PREFIX = ""


def activate(cfg, raw):
    """Bind the module-level data globals to one section's data, so the
    builders below render that section unchanged. Also registers the
    section's slug map, which the Men | Women switcher links use."""
    global CFG, SECTION_PATH, OUT_PREFIX
    global META, TEAMS, PLAYERS, GAPS, LINEUPS
    global COVERAGE, BUILT, FOOTER_LINE, TEAM_BY_NAME, SLUGS
    global LINEUPS_BY_TEAM, PLAYERS_BY_TEAM, TOP100, CONFS
    global CLUTCH_BY_TEAM, TREND_BY_TEAM, TREND_LU_BY_TEAM, TREND_TEAMS
    global SCOUTING
    CFG = cfg
    SECTION_PATH = cfg["path"]
    OUT_PREFIX = cfg["out"]
    META = raw["meta"]
    TEAMS = raw["teams"]
    PLAYERS = raw["players"]
    GAPS = raw["gaps"]
    LINEUPS = raw["lineups"]
    CLUTCH_BY_TEAM = {c["team"]: c for c in raw["clutch"]["teams"]}
    TREND_TEAMS = raw["trends"]["teams"]
    TREND_BY_TEAM = {t["team"]: t for t in TREND_TEAMS}
    TREND_LU_BY_TEAM = {team: {tuple(e["players"]): e for e in entries}
                        for team, entries in
                        raw["trends"]["lineups"].items()}
    SCOUTING = raw["scouting"]
    COVERAGE = long_date(META["coverage_through"])
    gen = datetime.fromisoformat(META["generated_at"]).astimezone(CT)
    BUILT = (f"{gen.strftime('%B %-d, %Y')}, "
             f"{gen.strftime('%-I:%M %p')} CT")
    FOOTER_LINE = f"Data through {COVERAGE} &middot; Built {BUILT}"
    TEAM_BY_NAME = {t["team"]: t for t in TEAMS}
    SLUGS = {}
    for t in TEAMS:
        s = slugify(t["team"])
        assert s not in SLUGS, f"slug collision: {s}"
        SLUGS[t["team"]] = s
    LINEUPS_BY_TEAM = {entry["team"]: entry for entry in LINEUPS}
    PLAYERS_BY_TEAM = {}
    for p in PLAYERS:
        PLAYERS_BY_TEAM.setdefault(p["team"], []).append(p)
    for roster in PLAYERS_BY_TEAM.values():
        roster.sort(key=lambda p: (-p["value"], -p["possessions"],
                             p["name"]))
    TOP100 = sorted(
        (p for p in PLAYERS if p["possessions"] >= TOP100_MIN_POSSESSIONS),
        key=lambda p: (-p["value"], -p["possessions"], p["name"]),
    )[:100]
    CONFS = sorted({t["conf"] for t in TEAMS})
    SECTIONS[cfg["section"]] = {"slugs": dict(SLUGS),
                                "teams": set(TEAM_BY_NAME)}


def top_counterpart(fname):
    """Href from a top-level page to the same page in the other section."""
    if CFG["section"] == "men":
        return f"women/{fname}"
    return f"../{fname}"


def team_counterpart(name):
    """Href from this section's team page for `name` to the other
    section's page for the same school — or to the other section's
    rankings when that school has no team there."""
    other = SECTIONS["women" if CFG["section"] == "men" else "men"]
    if CFG["section"] == "men":
        if name in other["teams"]:
            return f"../women/teams/{other['slugs'][name]}.html"
        return "../women/index.html"
    if name in other["teams"]:
        return f"../../teams/{other['slugs'][name]}.html"
    return "../../index.html"


MEN_RAW = load_section(DATA_DIR)
WOMEN_RAW = load_section(WOMEN_DATA_DIR)
activate(MEN_CFG, MEN_RAW)
activate(WOMEN_CFG, WOMEN_RAW)
activate(MEN_CFG, MEN_RAW)


def team_link(name, prefix=""):
    return f'<a href="{prefix}teams/{SLUGS[name]}.html">{esc(name)}</a>'


CANONICAL_BASE = "https://tendeep.net/"
OG_IMAGE = "https://tendeep.net/og-image.png"

def website_jsonld():
    return f"""<script type="application/ld+json">
{{"@context": "https://schema.org", "@type": "WebSite",
 "name": "Ten Deep", "url": "{CANONICAL_BASE}{SECTION_PATH}",
 "description": "NCAA {CFG['lower']} basketball ratings built from five-man lineup data: every Division I team rated as-played and at full strength, and a value for every player."}}
</script>"""


def index_jsonld():
    base = CANONICAL_BASE + SECTION_PATH
    return f"""<script type="application/ld+json">
{{"@context": "https://schema.org", "@graph": [
 {{"@type": "WebSite", "name": "Ten Deep", "url": "{base}",
  "description": "NCAA {CFG['lower']} basketball ratings built from five-man lineup data: every Division I team rated as-played and at full strength, and a value for every player."}},
 {{"@type": "Dataset", "name": "Ten Deep NCAA {CFG['lower']} basketball ratings",
  "description": "Team ratings (as-played and full-strength), player values, full-strength gaps and lineup data for all {len(TEAMS)} Division I teams, built from five-man lineup data and updated nightly. Free to use with credit to Ten Deep.",
  "url": "{base}",
  "creator": {{"@type": "Organization", "name": "Ten Deep",
              "url": "https://tendeep.net/"}},
  "publisher": {{"@type": "Organization", "name": "Ten Deep",
                "url": "https://tendeep.net/"}},
  "keywords": "NCAA, college basketball, team ratings, player ratings, lineup data",
  "distribution": [
    {{"@type": "DataDownload", "encodingFormat": "application/json",
     "contentUrl": "{base}data/teams.json"}},
    {{"@type": "DataDownload", "encodingFormat": "text/csv",
     "contentUrl": "{base}data/teams.csv"}},
    {{"@type": "DataDownload", "encodingFormat": "application/json",
     "contentUrl": "{base}data/players.json"}},
    {{"@type": "DataDownload", "encodingFormat": "text/csv",
     "contentUrl": "{base}data/players.csv"}}]}}]}}
</script>"""


def page(title, body, active="", prefix="", torvik=False, desc="",
         path="", jsonld="", section="men", counterpart="",
         asset_prefix=None):
    if asset_prefix is None:
        asset_prefix = prefix
    nav = [
        ("index.html", "Rankings", "rankings"),
        ("players.html", "Top 100 Players", "players"),
        ("gaps.html", "The Gap", "gaps"),
        ("about.html", "About", "about"),
    ]
    nav_html = "\n        ".join(
        f'<a href="{prefix}{href}"'
        + (' class="active"' if key == active else "")
        + f">{label}</a>"
        for href, label, key in nav
    )
    credit = ('<p>Comparison rankings from '
              '<a href="https://barttorvik.com">barttorvik.com</a>.</p>\n      ') \
        if torvik else ""
    # Footer nav: a quiet single line repeating this section's menu,
    # a link to the other section, and a Contact mailto link.
    footer_links = [
        f'<a href="{prefix}{href}">{label}</a>' for href, label, _ in nav
    ]
    if counterpart:
        other = "Women" if section == "men" else "Men"
        footer_links.append(f'<a href="{counterpart}">{other}</a>')
    footer_links.append(
        '<a href="mailto:info@tendeep.net">Contact</a>')
    footer_nav = " &middot; ".join(footer_links)
    if counterpart:
        if section == "men":
            switcher = ('<div class="switcher" aria-label="Men or women">'
                        '<span class="seg on">Men</span>'
                        f'<a class="seg" href="{counterpart}">Women</a></div>')
        else:
            switcher = ('<div class="switcher" aria-label="Men or women">'
                        f'<a class="seg" href="{counterpart}">Men</a>'
                        '<span class="seg on">Women</span></div>')
    else:
        switcher = ""
    # The logo/home link stays inside the edition being browsed:
    # asset_prefix walks back to the site root, so women's pages add
    # the women/ segment to reach their own home, not the men's.
    home_href = (f"{asset_prefix}women/index.html" if section == "women"
                 else f"{asset_prefix}index.html")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{CANONICAL_BASE}{path}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{CANONICAL_BASE}{path}">
<meta property="og:image" content="{OG_IMAGE}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{OG_IMAGE}">
{jsonld}<link rel="icon" type="image/png" sizes="32x32" href="{asset_prefix}assets/favicon-violet-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="{asset_prefix}assets/favicon-violet-16.png">
<link rel="stylesheet" href="{asset_prefix}assets/style.css">
<script data-goatcounter="https://tendeep.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a href="{home_href}" aria-label="Ten Deep — home"><picture><source srcset="{asset_prefix}assets/lockup-horizontal-white.svg" media="(prefers-color-scheme: dark)"><img class="lockup" src="{asset_prefix}assets/lockup-horizontal-violet.svg" alt="Ten Deep"></picture></a>
    <div class="header-right">
    {switcher}
    <nav class="site-nav">
        {nav_html}
    </nav>
    </div>
  </div>
</header>
<main>
  <div class="wrap">
{body}
  </div>
</main>
<footer class="site-footer">
  <div class="wrap">
    <a href="{home_href}" aria-label="Ten Deep — home"><picture><source srcset="{asset_prefix}assets/mark-white.svg" media="(prefers-color-scheme: dark)"><img class="mark" src="{asset_prefix}assets/mark-violet.svg" alt="Ten Deep"></picture></a>
    <div>
      <p>{FOOTER_LINE}</p>
      {credit}<p>Ten Deep — college basketball, rated by the lineups that actually play.</p>
      <p class="footer-nav">{footer_nav}</p>
    </div>
  </div>
</footer>
</body>
</html>
"""


def write(relpath, content):
    path = os.path.join(ROOT, OUT_PREFIX, relpath) if OUT_PREFIX \
        else os.path.join(ROOT, relpath)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


# ---------------------------------------------------------------- index

INDEX_JS = """
<script>
(function () {
  var PAGE_SIZE = 25;
  var table = document.getElementById('rankings');
  var tbody = table.querySelector('tbody');
  var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
  var search = document.getElementById('q');
  var confSel = document.getElementById('conf');
  var prevBtn = document.getElementById('prev');
  var nextBtn = document.getElementById('next');
  var pageInfo = document.getElementById('page-info');
  var countInfo = document.getElementById('count-info');
  var sortKey = 'rank', sortDir = 1, page = 0;

  function visible() {
    var q = search.value.trim().toLowerCase();
    var c = confSel.value;
    return rows.filter(function (r) {
      if (c && r.getAttribute('data-conf') !== c) return false;
      if (q && r.getAttribute('data-name').toLowerCase().indexOf(q) === -1) return false;
      return true;
    });
  }
  function render() {
    var vis = visible();
    vis.sort(function (a, b) {
      var x = a.getAttribute('data-' + sortKey), y = b.getAttribute('data-' + sortKey);
      var nx = parseFloat(x), ny = parseFloat(y);
      var cmp;
      if (!isNaN(nx) && !isNaN(ny)) { cmp = nx - ny; }
      else { cmp = String(x).localeCompare(String(y)); }
      return cmp * sortDir;
    });
    var pages = Math.max(1, Math.ceil(vis.length / PAGE_SIZE));
    if (page >= pages) page = pages - 1;
    if (page < 0) page = 0;
    rows.forEach(function (r) { r.style.display = 'none'; });
    vis.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).forEach(function (r) {
      tbody.appendChild(r); r.style.display = '';
    });
    pageInfo.textContent = 'Page ' + (page + 1) + ' of ' + pages;
    countInfo.textContent = vis.length + (vis.length === 1 ? ' team' : ' teams');
    prevBtn.disabled = page === 0;
    nextBtn.disabled = page >= pages - 1;
  }
  table.querySelectorAll('th.sortable').forEach(function (th) {
    th.addEventListener('click', function () {
      var key = th.getAttribute('data-key');
      if (sortKey === key) { sortDir = -sortDir; }
      else { sortKey = key; sortDir = th.getAttribute('data-dir') === 'desc' ? -1 : 1; }
      page = 0; render();
    });
  });
  search.addEventListener('input', function () { page = 0; render(); });
  confSel.addEventListener('change', function () { page = 0; render(); });
  prevBtn.addEventListener('click', function () { page--; render(); });
  nextBtn.addEventListener('click', function () { page++; render(); });
  render();
})();
</script>
"""


TREND_MIN_WINDOW_POSS = 250
TREND_MIN_WINDOW_GAMES = 4
TREND_TABLE_ROWS = 10


def build_trending():
    """League-wide recent form: last-5-games raw net vs season raw net
    (both from trends.json, unadjusted — the same basis as the lineup
    tables). Teams need a real window: 4+ games and 250+ possessions
    in it. Up and down lists are disjoint by construction."""
    pool = [t for t in TREND_TEAMS
            if t.get("diff") is not None
            and t["last5_games"] >= TREND_MIN_WINDOW_GAMES
            and t["last5_poss"] >= TREND_MIN_WINDOW_POSS]
    if len(pool) < 4:
        return ""
    up = sorted(pool, key=lambda t: (-t["diff"], -t["last5_poss"]))
    up = up[:TREND_TABLE_ROWS]
    up_names = {t["team"] for t in up}
    down = sorted((t for t in pool if t["team"] not in up_names),
                  key=lambda t: (t["diff"], -t["last5_poss"]))
    down = down[:TREND_TABLE_ROWS]

    def table(title, entries):
        rows = []
        for t in entries:
            rows.append(
                f'<tr><td class="name">{team_link(t["team"])}</td>'
                f'<td>{fmt_rating(t["last5_net"])}</td>'
                f'<td>{fmt_rating(t["season_net"])}</td>'
                f'<td class="pos">{fmt_rating(t["diff"])}</td>'
                f'<td>{fmt_int(t["last5_poss"])}</td></tr>')
        return (f"<h3>{title}</h3>\n"
                '<div class="table-scroll">\n<table>\n'
                '<thead><tr><th class="name">Team</th>'
                "<th>Last 5</th><th>Season</th><th>Swing</th>"
                "<th>Last-5 Poss</th></tr></thead>\n<tbody>\n"
                + "\n".join(rows) + "\n</tbody>\n</table>\n</div>")

    return f"""    <h2>Trending</h2>
    <p>Recent form: each team's raw net rating per 100 possessions
    over its last {TREND_MIN_WINDOW_GAMES}&ndash;5 games, against its
    full-season raw net. Raw means unadjusted for opponent strength —
    the same basis as the lineup tables. Teams needed at least
    {TREND_MIN_WINDOW_GAMES} games and {TREND_MIN_WINDOW_POSS}
    possessions in the window to be listed.</p>
{table("Trending up", up)}
{table("Trending down", down)}"""


def build_index():
    rows = []
    for t in TEAMS:
        rows.append(
            f'<tr data-rank="{t["rank"]}" data-name="{esc(t["team"])}" '
            f'data-conf="{esc(t["conf"])}" data-ap="{t["as_played"]}" '
            f'data-fs="{t["full_strength"]}" data-fsrank="{t["full_strength_rank"]}" '
            f'data-gap="{t["gap"]}" data-pace="{t["pace"]}" '
            f'data-torvik="{t["torvik_rank"]}">'
            f'<td>{t["rank"]}</td>'
            f'<td class="name">{team_link(t["team"])}</td>'
            f'<td class="name">{esc(t["conf"])}</td>'
            f'<td>{fmt_rating(t["as_played"])}</td>'
            f'<td>{fmt_rating(t["full_strength"])}</td>'
            f'<td>{t["full_strength_rank"]}</td>'
            f'<td>{fmt_rating(t["gap"])}</td>'
            f'<td>{t["games"]}</td>'
            f'<td>{fmt_int(t["possessions"])}</td>'
            f'<td>{t["pace"]:.1f}</td>'
            f'<td><a href="{esc(t["torvik_url"])}" target="_blank" '
            f'rel="noopener">{t["torvik_rank"]}</a></td></tr>'
        )
    conf_options = ['<option value="">All conferences</option>'] + [
        f'<option value="{esc(c)}">{esc(c)}</option>' for c in CONFS
    ]
    trending_html = build_trending()
    body = f"""    <h1>Team Rankings</h1>
    <p class="lede">Every Division I team, rated two ways from the five-man
    lineups that actually play. <strong>As-played</strong> is what a team has
    been worth with the rotation it has used; <strong>full-strength</strong>
    is what it projects to with a healthy rotation. Ratings are points per
    100 possessions against an average Division I team. Through {COVERAGE} —
    {fmt_int(META['games_included'])} games, all {len(TEAMS)} teams.
    <a href="about.html">How it works</a></p>
    <div class="controls">
      <label>Search <input type="search" id="q" placeholder="Team name"></label>
      <label>Conference <select id="conf">{''.join(conf_options)}</select></label>
      <span id="count-info" class="subtle"></span>
    </div>
    <div class="table-scroll">
    <table id="rankings">
      <thead>
        <tr>
          <th class="sortable" data-key="rank" data-dir="asc">#</th>
          <th class="name sortable" data-key="name" data-dir="asc">Team</th>
          <th class="name sortable" data-key="conf" data-dir="asc">Conf</th>
          <th class="sortable" data-key="ap" data-dir="desc">As-Played</th>
          <th class="sortable" data-key="fs" data-dir="desc">Full-Strength</th>
          <th class="sortable" data-key="fsrank" data-dir="asc">FS #</th>
          <th class="sortable" data-key="gap" data-dir="desc">Gap</th>
          <th>Games</th>
          <th>Poss</th>
          <th class="sortable" data-key="pace" data-dir="desc">Pace</th>
          <th class="sortable" data-key="torvik" data-dir="asc">Torvik</th>
        </tr>
      </thead>
      <tbody>
{chr(10).join(rows)}
      </tbody>
    </table>
    </div>
    <div class="pager">
      <button id="prev" type="button">&larr; Prev</button>
      <span id="page-info"></span>
      <button id="next" type="button">Next &rarr;</button>
    </div>
    <p class="subtle">Torvik comparison rankings from
    <a href="https://barttorvik.com">barttorvik.com</a>. Click a column
    heading to sort.</p>
{trending_html}
    <div class="downloads">
      <h2>Downloads</h2>
      <p>The full data behind this page, free to use with credit to Ten Deep:</p>
      <ul>
        <li><a href="data/teams.json">teams.json</a> &middot; <a href="data/teams.csv">teams.csv</a></li>
        <li><a href="data/players.json">players.json</a> &middot; <a href="data/players.csv">players.csv</a></li>
        <li><a href="data/clutch.json">clutch.json</a> &middot; <a href="data/trends.json">trends.json</a> &middot; <a href="data/scouting.json">scouting.json</a></li>
      </ul>
    </div>
{INDEX_JS}"""
    write("index.html", page(
        f"Ten Deep — NCAA {CFG['gender']} Basketball Team Ratings", body,
        active="rankings", torvik=True, path=SECTION_PATH,
        jsonld=index_jsonld(), section=CFG["section"],
        counterpart=top_counterpart("index.html"),
        asset_prefix="" if CFG["section"] == "men" else "../",
        desc=f"NCAA {CFG['lower']} basketball team ratings built from "
             f"five-man lineup data — all {len(TEAMS)} Division I teams "
             "rated as-played and at full strength, updated nightly."))


# -------------------------------------------------------------- players

def build_players():
    rows = []
    for i, p in enumerate(TOP100, 1):
        rows.append(
            f'<tr><td>{i}</td>'
            f'<td class="name">{esc(p["name"])}</td>'
            f'<td class="name">{team_link(p["team"])}</td>'
            f'<td>{esc(p["jersey"]) if p.get("jersey") else ""}</td>'
            f'<td class="pos">{fmt_rating(p["value"])}</td>'
            f'<td>{fmt_int(p["possessions"])}</td></tr>'
        )
    body = f"""    <h1>Top 100 Players</h1>
    <p class="lede">The highest-rated players in Division I, by value —
    contribution to {CFG['poss']} team's scoring margin per 100 possessions, compared
    with an average player. Minimum {TOP100_MIN_POSSESSIONS} possessions:
    possessions are the confidence meter, and a ranking like this should
    rest on evidence. Through {COVERAGE}.</p>
    <div class="table-scroll">
    <table>
      <thead>
        <tr><th>Rank</th><th class="name">Player</th><th class="name">Team</th>
        <th>#</th><th>Value</th><th>Possessions</th></tr>
      </thead>
      <tbody>
{chr(10).join(rows)}
      </tbody>
    </table>
    </div>
    <p class="subtle">Every rated player — all {fmt_int(len(PLAYERS))} of
    them — is in the <a href="data/players.json">full player data</a>,
    free to use with credit to Ten Deep.</p>"""
    write("players.html", page(
        CFG["players_title"], body, active="players",
        path=SECTION_PATH + "players.html", section=CFG["section"],
        counterpart=top_counterpart("players.html"),
        asset_prefix="" if CFG["section"] == "men" else "../",
        desc=f"The Top 100 players in NCAA {CFG['lower']} basketball, "
             "rated by Ten Deep from five-man lineup data: value per 100 "
             "possessions, jersey numbers, and possessions played."))


# ----------------------------------------------------------------- gaps

def gap_row(g, prefix=""):
    t = TEAM_BY_NAME[g["team"]]
    return (
        f'<tr><td class="name">{team_link(g["team"], prefix)}</td>'
        f'<td class="name">{esc(t["conf"])}</td>'
        f'<td>{fmt_rating(g["as_played"])}</td>'
        f'<td>{fmt_rating(g["full_strength"])}</td>'
        f'<td class="pos">{fmt_rating(g["gap"])}</td></tr>'
    )


def build_gaps():
    stories = [g for g in GAPS if g.get("story")]
    cards = []
    for g in stories:
        t = TEAM_BY_NAME[g["team"]]
        cards.append(
            f'<div class="story-card"><h3>{team_link(g["team"])}</h3>'
            f'<div class="nums">As-played {fmt_rating(g["as_played"])} '
            f'&middot; Full-strength {fmt_rating(g["full_strength"])} '
            f'&middot; Gap {fmt_rating(g["gap"])}</div>'
            f'<p>{esc(g["story"])} — the availability story behind the '
            f'number. {esc(g["team"])} has played {t["games"]} games '
            f'through {COVERAGE}.</p></div>'
        )
    helped = [g for g in GAPS if g["gap"] > 0][:GAP_TABLE_ROWS]
    hurt = sorted((g for g in GAPS if g["gap"] < 0),
                  key=lambda g: g["gap"])[:GAP_TABLE_ROWS]
    thead = ('<thead><tr><th class="name">Team</th><th class="name">Conf</th>'
             '<th>As-Played</th><th>Full-Strength</th><th>Gap</th></tr></thead>')
    body = f"""    <h1>The Gap</h1>
    <p class="lede">The gap is the difference between a team's as-played
    rating and its full-strength rating — the availability effect. A
    positive gap means the team has been playing short-handed and projects
    better when whole. A negative gap means its current results lean on a
    concentrated rotation and project down when the minutes spread across
    a healthy roster. Through {COVERAGE}.</p>
    <h2>The stories behind the biggest gaps</h2>
{chr(10).join(cards)}
    <h2>Helped most by who is missing</h2>
    <div class="table-scroll">
    <table>
      {thead}
      <tbody>
{chr(10).join(gap_row(g) for g in helped)}
      </tbody>
    </table>
    </div>
    <h2>Running ahead of their projection</h2>
    <div class="table-scroll">
    <table>
      {thead}
      <tbody>
{chr(10).join(gap_row(g) for g in hurt)}
      </tbody>
    </table>
    </div>"""
    write("gaps.html", page(
        CFG["gaps_title"], body, active="gaps",
        path=SECTION_PATH + "gaps.html", section=CFG["section"],
        counterpart=top_counterpart("gaps.html"),
        asset_prefix="" if CFG["section"] == "men" else "../",
        desc=f"The Ten Deep full-strength gap: which NCAA {CFG['lower']} "
             "basketball teams are playing short-handed, and which are "
             "running ahead of their healthy-rotation projection."))


# ---------------------------------------------------------------- teams

ROSTER_JS = """
<script>
(function () {
  var table = document.getElementById('roster');
  if (!table) return;
  var tbody = table.querySelector('tbody');
  var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
  var sortKey = 'value', sortDir = -1;
  function render() {
    var sorted = rows.slice().sort(function (a, b) {
      var x = a.getAttribute('data-' + sortKey);
      var y = b.getAttribute('data-' + sortKey);
      var cmp;
      if (sortKey === 'name') {
        cmp = String(x).localeCompare(String(y));
      } else {
        var nx = (x === '' || x === null) ? -1 : parseFloat(x);
        var ny = (y === '' || y === null) ? -1 : parseFloat(y);
        cmp = nx - ny;
      }
      return cmp * sortDir;
    });
    sorted.forEach(function (r) { tbody.appendChild(r); });
  }
  table.querySelectorAll('th.sortable').forEach(function (th) {
    th.addEventListener('click', function () {
      var key = th.getAttribute('data-key');
      if (sortKey === key) { sortDir = -sortDir; }
      else {
        sortKey = key;
        sortDir = th.getAttribute('data-dir') === 'desc' ? -1 : 1;
      }
      render();
    });
  });
})();
</script>
"""


def lineup_list(entries, kind, trend_map=None):
    items = []
    for e in entries:
        names = ", ".join(esc(n) for n in e["players"])
        meta = (f'{fmt_int(e["poss"])} possessions &middot; '
                f'net {fmt_rating(e["net"])} per 100')
        if trend_map:
            tr = trend_map.get(tuple(e["players"]))
            if tr and tr.get("last5_net") is not None \
                    and tr.get("last5_poss"):
                meta += (f' &middot; last 5 games: net '
                         f'{fmt_rating(tr["last5_net"])} '
                         f'({fmt_int(tr["last5_poss"])} poss)')
        items.append(
            f'<p class="lineup">{names}<br>'
            f'<span class="meta">{meta}</span></p>'
        )
    return (f"<h3>{kind}</h3>\n" + "\n".join(items)) if items else ""


def clutch_lineup_list(entries, kind):
    items = []
    for e in entries:
        names = ", ".join(esc(n) for n in e["players"])
        items.append(
            f'<p class="lineup">{names}<br>'
            f'<span class="meta">{fmt_int(e["poss"])} critical '
            f'possessions &middot; net {fmt_rating(e["net"])} per 100 '
            f'&middot; scored {e["off"]:.1f}, allowed {e["def"]:.1f} '
            f'&middot; ahead {e["ahead"]} &middot; tied {e["tied"]} '
            f'&middot; behind {e["behind"]}</span></p>'
        )
    return (f"<h3>{kind}</h3>\n" + "\n".join(items)) if items else ""


def build_clutch_section(name):
    c = CLUTCH_BY_TEAM.get(name)
    head = "<h2>Critical time</h2>\n"
    if CFG["section"] == "women":
        window = ("the fourth quarter or overtime")
    else:
        window = ("the second period or later, including overtime")
    expl = ('<p class="subtle">Possessions starting in the last 5:00 '
            f"of a period — {window} — "
            "with the margin within 5 points at the start "
            "of the possession. Lineups need 10+ critical possessions "
            "to be listed; the count always rides along — these are "
            "small samples by nature.</p>\n")
    if not c or not c.get("crit"):
        return (head + expl + "<p>No critical possessions yet this "
                "season — every late game has been decided by more "
                "than five points, or not reached the last five "
                "minutes close.</p>\n")
    crit, nonc = c["crit"], c.get("noncrit")
    facts = [
        ("Critical Net", fmt_rating(crit["net"]),
         f'{fmt_int(crit["poss"])} critical possessions'),
        ("Critical Offense", f'{crit["off"]:.1f}',
         "points per 100 critical possessions"),
        ("Critical Defense", f'{crit["def"]:.1f}',
         "points allowed per 100"),
    ]
    if nonc:
        facts.append(("The Rest of the Game", fmt_rating(nonc["net"]),
                      f'{fmt_int(nonc["poss"])} possessions'))
    facts_html = "".join(
        f'<div class="fact"><div class="k">{k}</div>'
        f'<div class="v">{v}</div><div class="subtle">{s}</div></div>'
        for k, v, s in facts)
    st = c["states"]

    def state_bit(label):
        s = st[label]
        if not s["poss"] or s["net"] is None:
            return f"{label} — no possessions"
        return (f"{label} — net {fmt_rating(s['net'])} "
                f"({fmt_int(s['poss'])} poss)")

    states_line = (
        "<p>By game state when the possession began: "
        + state_bit("ahead") + " &middot; " + state_bit("tied")
        + " &middot; " + state_bit("behind") + ".</p>\n")
    lineups = c["lineups"]
    lists = ""
    if lineups:
        best = lineups[:5]
        best_keys = {tuple(e["players"]) for e in best}
        rest = [e for e in lineups if tuple(e["players"]) not in best_keys]
        worst = sorted(rest, key=lambda e: (e["net"], -e["poss"]))[:5]
        lists = (clutch_lineup_list(best, "Best critical-time lineups")
                 + clutch_lineup_list(worst, "Worst critical-time lineups"))
    else:
        lists = ("<p>No lineup has reached 10 critical possessions "
                 "yet — the sample is still spread across too many "
                 "units.</p>\n")
    return (head + expl + f'<div class="team-facts">{facts_html}</div>\n'
            + states_line + lists)


def build_self_section(name):
    sc = SCOUTING["teams"].get(name)
    if not sc:
        return ""
    s = sc["self"]
    out = ["<h2>Self-scout</h2>\n"
           "<p>This team the way an opponent's staff sees it: the "
           "units they would target, the absences that hurt most, and "
           "the game states where it leaks.</p>\n"]
    if s["weak_units"]:
        items = []
        for u in s["weak_units"]:
            meta = (f'{fmt_int(u["poss"])} possessions &middot; net '
                    f'{fmt_rating(u["net"])} per 100')
            if u.get("crit_poss"):
                meta += (f' &middot; critical time: net '
                         f'{fmt_rating(u["crit_net"])} '
                         f'({fmt_int(u["crit_poss"])} poss)')
            items.append(
                f'<p class="lineup">'
                f'{", ".join(esc(n) for n in u["players"])}<br>'
                f'<span class="meta">{meta}</span></p>')
        out.append("<h3>Weakest heavily-used lineups</h3>\n"
                   + "\n".join(items))
    if s["on_off"]:
        rows = []
        for o in s["on_off"]:
            rows.append(
                f'<tr><td class="name">{esc(o["player"])}</td>'
                f'<td>{fmt_rating(o["on_net"])}</td>'
                f'<td>{fmt_rating(o["off_net"])}</td>'
                f'<td class="pos">{fmt_rating(o["drop"])}</td>'
                f'<td>{fmt_int(o["on_poss"])}</td>'
                f'<td>{fmt_int(o["off_poss"])}</td></tr>')
        out.append(
            "<h3>With and without</h3>\n"
            "<p class=\"subtle\">Team net per 100 possessions with "
            "each heavily-used player on the floor vs. off it. The "
            "difference is the drop an opponent plays for when he "
            "sits.</p>\n"
            '<div class="table-scroll">\n<table>\n<thead><tr>'
            '<th class="name">Player</th><th>On</th><th>Off</th>'
            "<th>Difference</th><th>On Poss</th><th>Off Poss</th>"
            "</tr></thead>\n<tbody>\n"
            + "\n".join(rows) + "\n</tbody>\n</table>\n</div>")
    sw = s.get("state_weak_units") or {}
    state_bits = []
    for st, label in (("ahead", "protecting a lead"),
                      ("behind", "chasing the game")):
        for u in sw.get(st, []):
            state_bits.append(
                f'<p class="lineup">'
                f'{", ".join(esc(n) for n in u["players"])}<br>'
                f'<span class="meta">{label} &middot; '
                f'{fmt_int(u["poss"])} critical possessions &middot; '
                f'net {fmt_rating(u["net"])} per 100</span></p>')
    if state_bits:
        out.append("<h3>Vulnerable game states</h3>\n"
                   + "\n".join(state_bits))
    if s["hurt_by"]:
        items = []
        for h in s["hurt_by"]:
            items.append(
                f'<p class="lineup">'
                f'{team_link(h["team"], "../")} — '
                f'{", ".join(esc(n) for n in h["players"])}<br>'
                f'<span class="meta">{fmt_int(h["poss"])} head-to-head '
                f'possessions &middot; net {fmt_rating(h["net"])} '
                f'per 100 &middot; actual</span></p>')
        out.append("<h3>Opponent units that have hurt this team</h3>\n"
                   + "\n".join(items))
    if s["projected_threats"]:
        items = []
        for h in s["projected_threats"]:
            items.append(
                f'<p class="lineup">'
                f'{team_link(h["team"], "../")} — '
                f'{", ".join(esc(n) for n in h["players"])}<br>'
                f'<span class="meta">projected net '
                f'{fmt_rating(h["net"])} per 100 against this '
                f'team\'s most-used unit &middot; projection</span></p>')
        out.append("<h3>Projected threats</h3>\n"
                   "<p class=\"subtle\">Each opponent's best unit, "
                   "projected from player values against this team's "
                   "most-used unit. Projections are model estimates, "
                   "not observed results.</p>\n" + "\n".join(items))
    return "\n".join(out) + "\n"


SCOUT_JS = """
<script>
(function () {
  var dataEl = document.getElementById('scout-data');
  var sel = document.getElementById('scout-sel');
  var out = document.getElementById('scout-out');
  if (!dataEl || !sel || !out) return;
  var data = JSON.parse(dataEl.textContent);
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function fmt(x) {
    var v = Math.round(x * 10) / 10;
    return (v > 0 ? '+' : '') + v.toFixed(1);
  }
  function render() {
    var key = sel.value;
    if (!key) { out.innerHTML = ''; return; }
    var opp = null;
    data.opponents.forEach(function (o) { if (o.team === key) opp = o; });
    if (!opp) { out.innerHTML = ''; return; }
    var html = '<h3>' + esc(opp.team) + ' — their units</h3>';
    opp.units.forEach(function (u) {
      var meta = u.poss.toLocaleString('en-US') + ' possessions &middot; net '
        + fmt(u.net) + ' per 100';
      if (u.crit_poss) {
        meta += ' &middot; critical time: net ' + fmt(u.crit_net)
          + ' (' + u.crit_poss + ' poss)';
      }
      if (u.target) meta += ' &middot; <span class="pos">target</span>';
      html += '<p class="lineup">' + u.players.map(esc).join(', ')
        + '<br><span class="meta">' + meta + '</span></p>';
    });
    var actual = {};
    opp.actual_counters.forEach(function (c) {
      actual[c.players.join('|')] = c;
    });
    var counters = data.our_units.map(function (u) {
      var a = actual[u.players.join('|')];
      if (a) {
        return { players: u.players, poss: u.poss, basis: 'actual',
                 vs: a.vs_poss, net: a.net };
      }
      return { players: u.players, poss: u.poss, basis: 'projection',
               vs: 0, net: Math.round((u.value - opp.opp_unit_value) * 10) / 10 };
    });
    counters.sort(function (x, y) {
      return (y.net - x.net) || (y.poss - x.poss);
    });
    counters = counters.slice(0, 6);
    if (counters.length) {
      html += '<h3>Our counters</h3>';
      html += '<p class="subtle">Our qualifying units against '
        + esc(opp.team) + "'s most-used units. Rows marked "
        + '<strong>actual</strong> are real head-to-head possessions '
        + 'from this season; rows marked <strong>projection</strong> '
        + 'are estimated from player values.</p>';
      counters.forEach(function (c) {
        var meta = c.poss.toLocaleString('en-US')
          + ' season possessions &middot; net ' + fmt(c.net)
          + ' per 100 &middot; ' + c.basis;
        if (c.basis === 'actual') {
          meta += ' (' + c.vs + ' head-to-head poss)';
        }
        html += '<p class="lineup">' + c.players.map(esc).join(', ')
          + '<br><span class="meta">' + meta + '</span></p>';
      });
    }
    out.innerHTML = html;
  }
  sel.addEventListener('change', render);
})();
</script>
"""


def build_scout_section(name):
    sc = SCOUTING["teams"].get(name)
    if not sc or not sc["opponents"]:
        return ""
    opps = sorted(sc["opponents"],
                  key=lambda o: (not o["played"], o["team"]))
    options = ['<option value="">Choose an opponent…</option>']
    for o in opps:
        tag = "played" if o["played"] else "conference"
        options.append(f'<option value="{esc(o["team"])}">'
                       f'{esc(o["team"])} ({tag})</option>')
    payload = {"our_units": sc["our_units"],
               "opponents": sc["opponents"]}
    payload_json = json.dumps(payload).replace("</", "<\\/")
    return f"""    <h2>Scouting</h2>
    <p>Pick an opponent — one this team has played, or a conference
    opponent — to see the five-man units they actually lean on, the
    ones to target, and the units of ours that answer them.</p>
    <div class="controls">
      <label>Opponent <select id="scout-sel">{''.join(options)}</select></label>
    </div>
    <div id="scout-out"></div>
<script type="application/json" id="scout-data">{payload_json}</script>
{SCOUT_JS}
"""


def build_team_pages():
    gap_by_team = {g["team"]: g for g in GAPS}
    for t in TEAMS:
        name = t["team"]
        g = gap_by_team[name]
        story_html = ""
        if g.get("story"):
            story_html = (f'<p><strong>The availability story:</strong> '
                          f'{esc(g["story"])}.</p>')
        roster_rows = []
        for p in PLAYERS_BY_TEAM.get(name, []):
            jersey = p.get("jersey") or ""
            roster_rows.append(
                f'<tr data-jersey="{esc(jersey)}" '
                f'data-name="{esc(p["name"])}" data-value="{p["value"]}" '
                f'data-poss="{p["possessions"]}">'
                f'<td>{esc(jersey)}</td>'
                f'<td class="name">{esc(p["name"])}</td>'
                f'<td>{fmt_rating(p["value"])}</td>'
                f'<td>{fmt_int(p["possessions"])}</td></tr>'
            )
        lu = LINEUPS_BY_TEAM.get(name)
        lineups_html = ""
        if lu:
            n_units = lu.get("qualifying_units", 0)
            units_phrase = (f"{n_units} unit qualifies" if n_units == 1
                            else f"{n_units} units qualify")
            lineups_html = (
                "<h2>Lineups</h2>\n"
                '<p class="subtle">Five-man units with 25+ possessions '
                f"together &middot; {units_phrase} &middot; Net rating "
                "per 100 possessions &middot; A unit never appears in "
                "both lists.</p>\n"
                + lineup_list(lu.get("best", []), "Best lineups",
                              TREND_LU_BY_TEAM.get(name))
                + lineup_list(lu.get("worst", []), "Worst lineups",
                              TREND_LU_BY_TEAM.get(name))
            )
        tr = TREND_BY_TEAM.get(name)
        form_html = ""
        if tr and tr.get("last5_net") is not None:
            form_html = (
                f'<p><strong>Recent form:</strong> raw net '
                f'{fmt_rating(tr["last5_net"])} per 100 over the last '
                f'{tr["last5_games"]} games '
                f'({fmt_int(tr["last5_poss"])} possessions), against '
                f'{fmt_rating(tr["season_net"])} for the season — a '
                f'swing of {fmt_rating(tr["diff"])}. Raw net is '
                f'unadjusted for opponent strength.</p>')
        clutch_html = build_clutch_section(name)
        self_html = build_self_section(name)
        scout_html = build_scout_section(name)
        body = f"""    <h1>{esc(name)}</h1>
    <p class="subtle">{esc(t['conf'])} &middot; {t['games']} games &middot;
    {fmt_int(t['possessions'])} team possessions &middot; through {COVERAGE}</p>
    <div class="team-facts">
      <div class="fact"><div class="k">As-Played</div><div class="v">{fmt_rating(t['as_played'])}</div><div class="subtle">rank #{t['rank']} of {len(TEAMS)}</div></div>
      <div class="fact"><div class="k">Full-Strength</div><div class="v">{fmt_rating(t['full_strength'])}</div><div class="subtle">rank #{t['full_strength_rank']} of {len(TEAMS)}</div></div>
      <div class="fact"><div class="k">Gap</div><div class="v">{fmt_rating(t['gap'])}</div><div class="subtle">availability effect</div></div>
      <div class="fact"><div class="k">Torvik Rank</div><div class="v"><a href="{esc(t['torvik_url'])}" target="_blank" rel="noopener">{t['torvik_rank']}</a></div><div class="subtle">barttorvik.com</div></div>
    </div>
    {story_html}
    {form_html}
    <h2>Roster</h2>
    <p>Every rated player, by value — margin contribution per 100
    possessions versus an average player. Click a column heading to
    sort.</p>
    <div class="table-scroll">
    <table id="roster">
      <thead><tr>
        <th class="sortable" data-key="jersey" data-dir="asc">#</th>
        <th class="name sortable" data-key="name" data-dir="asc">Player</th>
        <th class="sortable" data-key="value" data-dir="desc">Value</th>
        <th class="sortable" data-key="poss" data-dir="desc">Possessions</th>
      </tr></thead>
      <tbody>
{chr(10).join(roster_rows)}
      </tbody>
    </table>
    </div>
{ROSTER_JS}
    {lineups_html}
    {clutch_html}
    {self_html}
    {scout_html}
    <p><a href="../index.html">&larr; All teams</a></p>"""
        write(f"teams/{SLUGS[name]}.html", page(
            f"{name} {CFG['team_word']}Basketball — Ten Deep", body,
            prefix="../", torvik=True,
            path=f"{SECTION_PATH}teams/{SLUGS[name]}.html",
            section=CFG["section"], counterpart=team_counterpart(name),
            asset_prefix="../" if CFG["section"] == "men" else "../../",
            desc=f"{name} {CFG['team_lower']}basketball — Ten Deep "
                 f"rating, roster, best & worst lineups, 2026-27: "
                 f"as-played and full-strength ratings and player "
                 f"values."))


# ---------------------------------------------------------------- about

def build_about():
    top10 = sorted(TEAMS, key=lambda t: t["rank"])[:10]
    top_rows = []
    for t in top10:
        top_rows.append(
            f'<tr><td>{t["rank"]}</td>'
            f'<td class="name">{team_link(t["team"])}</td>'
            f'<td>{fmt_rating(t["as_played"])}</td>'
            f'<td>{fmt_rating(t["full_strength"])}</td>'
            f'<td>{fmt_rating(t["gap"])}</td></tr>'
        )
    p_rows = []
    for i, p in enumerate(TOP100[:10], 1):
        p_rows.append(
            f'<tr><td>{i}</td><td class="name">{esc(p["name"])}</td>'
            f'<td class="name">{team_link(p["team"])}</td>'
            f'<td>{fmt_rating(p["value"])}</td>'
            f'<td>{fmt_int(p["possessions"])}</td></tr>'
        )
    ts = TEAM_BY_NAME["Texas Southern"]
    uconn = TEAM_BY_NAME["Connecticut"]
    ill = TEAM_BY_NAME["Illinois"]
    hou = TEAM_BY_NAME["Houston"]
    example_edge = ill["as_played"] - hou["as_played"]
    body = f"""    <h1>About Ten Deep</h1>
    <p class="lede"><strong>College basketball, rated by the lineups that
    actually play.</strong></p>
    <p>Most ratings start from final scores. Ten Deep starts one level
    down — from the five-man lineups on the floor, possession by
    possession — and builds everything else up from there: a value for
    every player in Division I, and two ratings for every team. All
    {len(TEAMS)} teams, every game, updated nightly.</p>
    <p><strong>Which lineups get shown:</strong> each team page lists
    the five-man units that have played at least 25 possessions
    together this season — a floor that keeps one good minute from
    counting as a lineup. A unit's net rating is the points it scored
    minus the points it allowed, per 100 possessions, while that unit
    was on the floor. The best and worst lists show up to five units
    each, drawn from that qualifying pool, and a unit never appears in
    both lists — so a team with few qualifying units may show a
    shorter worst list, or none at all.</p>
    <p class="subtle">All figures below are through {COVERAGE}:
    {fmt_int(META['games_included'])} Division I vs. Division I games,
    {fmt_int(len(PLAYERS))} players rated.</p>
    <h2>How it works</h2>
    <p><strong>1. Every lineup, reconstructed.</strong> Play-by-play
    records every substitution, so we can rebuild each stint — each
    stretch where the same ten players share the floor — along with how
    many possessions it lasted and what the score did during it.</p>
    <p><strong>2. Every player, separated.</strong> A single statistical
    model (an adjusted plus-minus model, fit over all stints at once)
    untangles those stints. When a lineup outscores its opponent, the
    credit is divided among the five players on the floor — accounting
    for who their teammates were and who they were guarding. What comes
    out is a value for every player: how much he moves his team's scoring
    margin, per 100 possessions, compared with an average player taking
    the same minutes. Players with little playing time are pulled toward
    average, so two good minutes off the bench can't outrank a season of
    evidence.</p>
    <p><strong>3. Teams, added back up.</strong> A team's rating is its
    players' values combined — two different ways, which is where it
    gets interesting.</p>
    <h2>Two ratings for every team</h2>
    <p><strong>As-played</strong> weights each player by the minutes he
    has actually played. It is what the team has genuinely been worth
    with the rotation it has actually used — injuries, foul trouble,
    short benches and all.</p>
    <p><strong>Full-strength</strong> uses the same player values but
    deals the minutes out the way a healthy rotation would: each player
    at his normal per-game workload across a standard game, nobody
    stretched past 36 minutes. It answers a different question: <em>how
    good is this team when it's whole?</em></p>
    <p>The difference between the two — the <strong>gap</strong> — is the
    availability effect, and it runs in both directions:</p>
    <p><strong>{esc(ts['team'])}</strong> rates {fmt_rating(ts['as_played'])}
    as-played but {fmt_rating(ts['full_strength'])} at full strength, a gap
    of <strong>{fmt_rating(ts['gap'])}</strong> — the largest in the
    country. Major Freeman has missed 8 of their 12 games. The as-played
    number describes the team that has been showing up; the full-strength
    number describes the one that will show up when he returns.</p>
    <p><strong>{esc(uconn['team'])}</strong> runs the other way:
    {fmt_rating(uconn['as_played'])} as-played,
    {fmt_rating(uconn['full_strength'])} at full strength, a gap of
    <strong>{fmt_rating(uconn['gap'])}</strong>. Their current results
    lean on a concentrated rotation; spread the minutes across the full
    healthy roster and the projection comes back down. A negative gap
    doesn't mean a team is bad — Connecticut is a top-ten team either
    way — it means its current form is running ahead of its
    healthy-rotation projection.</p>
    <h2>The top of the board, right now</h2>
    <div class="table-scroll">
    <table>
      <thead><tr><th>#</th><th class="name">Team</th><th>As-Played</th>
      <th>Full-Strength</th><th>Gap</th></tr></thead>
      <tbody>
{chr(10).join(top_rows)}
      </tbody>
    </table>
    </div>
    <h3>The highest-rated players in the country</h3>
    <div class="table-scroll">
    <table>
      <thead><tr><th>#</th><th class="name">Player</th><th class="name">Team</th>
      <th>Value</th><th>Possessions</th></tr></thead>
      <tbody>
{chr(10).join(p_rows)}
      </tbody>
    </table>
    </div>
    <p class="subtle">Players with at least {TOP100_MIN_POSSESSIONS}
    possessions. The full list is on the
    <a href="players.html">Top 100 page</a>.</p>
    <h2>How to gauge a team</h2>
    <p>A Ten Deep rating is <strong>points per 100 possessions against an
    average Division I team</strong>. {esc(ill['team'])} at
    {fmt_rating(ill['as_played'])} would expect to outscore an average
    team by about {ill['as_played']:.0f} points over 100 possessions on a
    neutral court.</p>
    <p><strong>Comparing two teams:</strong> subtract. {esc(ill['team'])}
    ({fmt_rating(ill['as_played'])}) against {esc(hou['team'])}
    ({fmt_rating(hou['as_played'])}) is a {example_edge:.1f}-point edge
    per 100 possessions. A college game runs about 70 possessions, so
    multiply by 0.7 for a per-game expectation — roughly a
    {example_edge * 0.7:.0f}-point {esc(ill['team'])} edge on a neutral
    floor. Home court is worth a few points on top of that; the model
    fits it from the data rather than assuming it.</p>
    <p><strong>The ratings are pace-free.</strong> Because everything is
    per 100 possessions, a fast team and a slow team are compared on
    equal footing.</p>
    <p><strong>There are no preseason expectations baked in.</strong> Ten
    Deep uses only games played this season — no recruiting rankings, no
    last-year carryover. Early in the season that makes it more reactive
    than ratings that blend in priors; by conference play the evidence
    mostly speaks for itself. (For reference, its ordering already tracks
    the established ratings closely — but it gets there from lineups
    alone.)</p>
    <h2>How to gauge a player</h2>
    <p>A player's value is <strong>his contribution to his team's scoring
    margin per 100 possessions, versus an average player</strong> — not
    his scoring average. It counts everything that moves the margin:
    scoring, passing, defense, spacing, rebounding position. A lockdown
    defender who rarely shoots can rate highly; a high-volume scorer
    whose team doesn't outscore anyone during his minutes will not.</p>
    <p>Rough bands, on this season's scale:</p>
    <ul>
      <li><strong>+15 or better</strong> — among the best players in the country</li>
      <li><strong>+10 to +15</strong> — a star; the player a team is built around</li>
      <li><strong>+5 to +10</strong> — a strong starter</li>
      <li><strong>0 to +5</strong> — a solid rotation player</li>
      <li><strong>Around 0</strong> — an average Division I player (a real accomplishment across {len(TEAMS)} teams)</li>
      <li><strong>Below 0</strong> — so far, his minutes have gone better with someone else — check the possessions before concluding much</li>
    </ul>
    <p>That last column matters: <strong>possessions are the confidence
    meter.</strong> A value built on 800 possessions is settled; a +9
    built on 120 possessions is a promising start, nothing more. The
    model already discounts small samples toward average, and values move
    as the minutes accumulate.</p>
    <p>One honest limitation: a player's value is a single number covering
    both ends of the floor. Ten Deep can tell you a player is worth +11;
    it won't pretend to know exactly how much of that is his shooting and
    how much is his defense.</p>
    <h2>Why "Ten Deep"?</h2>
    <p>Every stint puts ten players on the floor, and every one of them
    is in the model. Ten Deep rates all ten — and every rotation player
    behind them, which is how deep a college bench really has to go.</p>
    <p class="subtle">Ten Deep is rebuilt nightly from the previous day's
    games. A small number of games each season arrive without usable
    play-by-play and can't be included; every rating notes the coverage
    it rests on. Comparison rankings from
    <a href="https://barttorvik.com">barttorvik.com</a>.</p>
    <h2>Contact</h2>
    <p>Questions, corrections, or a rating you think is wrong? Email
    <a href="mailto:info@tendeep.net">info@tendeep.net</a>.</p>
    <div class="downloads">
      <h2>Downloads</h2>
      <p>The data behind the site, free to use with credit to Ten Deep:</p>
      <ul>
        <li><a href="data/teams.json">teams.json</a> &middot; <a href="data/teams.csv">teams.csv</a></li>
        <li><a href="data/players.json">players.json</a> &middot; <a href="data/players.csv">players.csv</a></li>
        <li><a href="data/clutch.json">clutch.json</a> &middot; <a href="data/trends.json">trends.json</a> &middot; <a href="data/scouting.json">scouting.json</a></li>
      </ul>
    </div>"""
    write("about.html", page(
        "Ten Deep — About", body, active="about", torvik=True,
        path="about.html", jsonld=website_jsonld(), section="men",
        counterpart="women/about.html",
        desc="How Ten Deep works: the methodology behind its "
             "lineup-based NCAA men's basketball ratings — as-played "
             "vs full-strength, player values, and the gap."))


def build_about_women():
    """The women's About page: the same methodology as the men's,
    with examples computed from the women's data (nothing hardcoded —
    the men's page predates that discipline and keeps its examples)."""
    top10 = sorted(TEAMS, key=lambda t: t["rank"])[:10]
    top_rows = []
    for t in top10:
        top_rows.append(
            f'<tr><td>{t["rank"]}</td>'
            f'<td class="name">{team_link(t["team"])}</td>'
            f'<td>{fmt_rating(t["as_played"])}</td>'
            f'<td>{fmt_rating(t["full_strength"])}</td>'
            f'<td>{fmt_rating(t["gap"])}</td></tr>'
        )
    p_rows = []
    for i, p in enumerate(TOP100[:10], 1):
        p_rows.append(
            f'<tr><td>{i}</td><td class="name">{esc(p["name"])}</td>'
            f'<td class="name">{team_link(p["team"])}</td>'
            f'<td>{fmt_rating(p["value"])}</td>'
            f'<td>{fmt_int(p["possessions"])}</td></tr>'
        )
    big = next(g for g in GAPS if g.get("story"))
    big_t = TEAM_BY_NAME[big["team"]]
    m = re.match(r"(.+?) \(missed (\d+) of (\d+) games\)", big["story"])
    if m:
        missed_line = (f"{m.group(1)} has missed {m.group(2)} of their "
                       f"{m.group(3)} games.")
    else:
        missed_line = esc(big["story"]) + "."
    neg = next(t for t in sorted(TEAMS, key=lambda t: t["rank"])
               if t["gap"] <= -3.0 and t["rank"] <= 10
               and t["full_strength_rank"] <= 10)
    first = TEAM_BY_NAME[sorted(TEAMS, key=lambda t: t["rank"])[0]["team"]]
    fifth = TEAM_BY_NAME[sorted(TEAMS, key=lambda t: t["rank"])[4]["team"]]
    example_edge = first["as_played"] - fifth["as_played"]
    body = f"""    <h1>About Ten Deep — Women's Edition</h1>
    <p class="lede"><strong>College basketball, rated by the lineups that
    actually play.</strong></p>
    <p>Most ratings start from final scores. Ten Deep starts one level
    down — from the five-man lineups on the floor, possession by
    possession — and builds everything else up from there: a value for
    every player in Division I, and two ratings for every team. All
    {len(TEAMS)} teams, every game, updated nightly.</p>
    <p>The women's edition uses exactly the same method as the men's —
    the same stint reconstruction, the same adjusted plus-minus model
    with the same settings — fit to the women's games. Nothing about
    the method changes; only the data does.</p>
    <p><strong>Which lineups get shown:</strong> each team page lists
    the five-man units that have played at least 25 possessions
    together this season — a floor that keeps one good minute from
    counting as a lineup. A unit's net rating is the points it scored
    minus the points it allowed, per 100 possessions, while that unit
    was on the floor. The best and worst lists show up to five units
    each, drawn from that qualifying pool, and a unit never appears in
    both lists — so a team with few qualifying units may show a
    shorter worst list, or none at all.</p>
    <p class="subtle">All figures below are through {COVERAGE}:
    {fmt_int(META['games_included'])} Division I vs. Division I games,
    {fmt_int(len(PLAYERS))} players rated.</p>
    <h2>How it works</h2>
    <p><strong>1. Every lineup, reconstructed.</strong> Play-by-play
    records every substitution, so we can rebuild each stint — each
    stretch where the same ten players share the floor — along with how
    many possessions it lasted and what the score did during it.</p>
    <p><strong>2. Every player, separated.</strong> A single statistical
    model (an adjusted plus-minus model, fit over all stints at once)
    untangles those stints. When a lineup outscores its opponent, the
    credit is divided among the five players on the floor — accounting
    for who their teammates were and who they were guarding. What comes
    out is a value for every player: how much she moves her team's scoring
    margin, per 100 possessions, compared with an average player taking
    the same minutes. Players with little playing time are pulled toward
    average, so two good minutes off the bench can't outrank a season of
    evidence.</p>
    <p><strong>3. Teams, added back up.</strong> A team's rating is its
    players' values combined — two different ways, which is where it
    gets interesting.</p>
    <h2>Two ratings for every team</h2>
    <p><strong>As-played</strong> weights each player by the minutes she
    has actually played. It is what the team has genuinely been worth
    with the rotation it has actually used — injuries, foul trouble,
    short benches and all.</p>
    <p><strong>Full-strength</strong> uses the same player values but
    deals the minutes out the way a healthy rotation would: each player
    at her normal per-game workload across a standard game, nobody
    stretched past 36 minutes. It answers a different question: <em>how
    good is this team when it's whole?</em></p>
    <p>The difference between the two — the <strong>gap</strong> — is the
    availability effect, and it runs in both directions:</p>
    <p><strong>{esc(big_t['team'])}</strong> rates {fmt_rating(big_t['as_played'])}
    as-played but {fmt_rating(big_t['full_strength'])} at full strength, a gap
    of <strong>{fmt_rating(big_t['gap'])}</strong> — the largest in the
    country. {missed_line} The as-played
    number describes the team that has been showing up; the full-strength
    number describes the one that will show up when she returns.</p>
    <p><strong>{esc(neg['team'])}</strong> runs the other way:
    {fmt_rating(neg['as_played'])} as-played,
    {fmt_rating(neg['full_strength'])} at full strength, a gap of
    <strong>{fmt_rating(neg['gap'])}</strong>. Their current results
    lean on a concentrated rotation; spread the minutes across the full
    healthy roster and the projection comes back down. A negative gap
    doesn't mean a team is bad — {esc(neg['team'])} is a top-ten team either
    way — it means its current form is running ahead of its
    healthy-rotation projection.</p>
    <h2>The top of the board, right now</h2>
    <div class="table-scroll">
    <table>
      <thead><tr><th>#</th><th class="name">Team</th><th>As-Played</th>
      <th>Full-Strength</th><th>Gap</th></tr></thead>
      <tbody>
{chr(10).join(top_rows)}
      </tbody>
    </table>
    </div>
    <h3>The highest-rated players in the country</h3>
    <div class="table-scroll">
    <table>
      <thead><tr><th>#</th><th class="name">Player</th><th class="name">Team</th>
      <th>Value</th><th>Possessions</th></tr></thead>
      <tbody>
{chr(10).join(p_rows)}
      </tbody>
    </table>
    </div>
    <p class="subtle">Players with at least {TOP100_MIN_POSSESSIONS}
    possessions. The full list is on the
    <a href="players.html">Top 100 page</a>.</p>
    <h2>How to gauge a team</h2>
    <p>A Ten Deep rating is <strong>points per 100 possessions against an
    average Division I team</strong>. {esc(first['team'])} at
    {fmt_rating(first['as_played'])} would expect to outscore an average
    team by about {first['as_played']:.0f} points over 100 possessions on a
    neutral court.</p>
    <p><strong>Comparing two teams:</strong> subtract. {esc(first['team'])}
    ({fmt_rating(first['as_played'])}) against {esc(fifth['team'])}
    ({fmt_rating(fifth['as_played'])}) is a {example_edge:.1f}-point edge
    per 100 possessions. A college game runs about 70 possessions, so
    multiply by 0.7 for a per-game expectation — roughly a
    {example_edge * 0.7:.0f}-point {esc(first['team'])} edge on a neutral
    floor. Home court is worth a few points on top of that; the model
    fits it from the data rather than assuming it.</p>
    <p><strong>The ratings are pace-free.</strong> Because everything is
    per 100 possessions, a fast team and a slow team are compared on
    equal footing.</p>
    <p><strong>There are no preseason expectations baked in.</strong> Ten
    Deep uses only games played this season — no recruiting rankings, no
    last-year carryover. Early in the season that makes it more reactive
    than ratings that blend in priors; by conference play the evidence
    mostly speaks for itself. (For reference, its ordering already tracks
    the established ratings closely — but it gets there from lineups
    alone.)</p>
    <h2>How to gauge a player</h2>
    <p>A player's value is <strong>her contribution to her team's scoring
    margin per 100 possessions, versus an average player</strong> — not
    her scoring average. It counts everything that moves the margin:
    scoring, passing, defense, spacing, rebounding position. A lockdown
    defender who rarely shoots can rate highly; a high-volume scorer
    whose team doesn't outscore anyone during her minutes will not.</p>
    <p>Rough bands, on this season's scale:</p>
    <ul>
      <li><strong>+15 or better</strong> — among the best players in the country</li>
      <li><strong>+10 to +15</strong> — a star; the player a team is built around</li>
      <li><strong>+5 to +10</strong> — a strong starter</li>
      <li><strong>0 to +5</strong> — a solid rotation player</li>
      <li><strong>Around 0</strong> — an average Division I player (a real accomplishment across {len(TEAMS)} teams)</li>
      <li><strong>Below 0</strong> — so far, her minutes have gone better with someone else — check the possessions before concluding much</li>
    </ul>
    <p>That last column matters: <strong>possessions are the confidence
    meter.</strong> A value built on 800 possessions is settled; a +9
    built on 120 possessions is a promising start, nothing more. The
    model already discounts small samples toward average, and values move
    as the minutes accumulate.</p>
    <p>One honest limitation: a player's value is a single number covering
    both ends of the floor. Ten Deep can tell you a player is worth +11;
    it won't pretend to know exactly how much of that is her shooting and
    how much is her defense.</p>
    <h2>Why "Ten Deep"?</h2>
    <p>Every stint puts ten players on the floor, and every one of them
    is in the model. Ten Deep rates all ten — and every rotation player
    behind them, which is how deep a college bench really has to go.</p>
    <p class="subtle">Ten Deep is rebuilt nightly from the previous day's
    games. A small number of games each season arrive without usable
    play-by-play and can't be included; every rating notes the coverage
    it rests on. Comparison rankings from
    <a href="https://barttorvik.com">barttorvik.com</a>.</p>
    <h2>Contact</h2>
    <p>Questions, corrections, or a rating you think is wrong? Email
    <a href="mailto:info@tendeep.net">info@tendeep.net</a>.</p>
    <div class="downloads">
      <h2>Downloads</h2>
      <p>The data behind the site, free to use with credit to Ten Deep:</p>
      <ul>
        <li><a href="data/teams.json">teams.json</a> &middot; <a href="data/teams.csv">teams.csv</a></li>
        <li><a href="data/players.json">players.json</a> &middot; <a href="data/players.csv">players.csv</a></li>
        <li><a href="data/clutch.json">clutch.json</a> &middot; <a href="data/trends.json">trends.json</a> &middot; <a href="data/scouting.json">scouting.json</a></li>
      </ul>
    </div>"""
    write("about.html", page(
        "Ten Deep — About the Women's Edition", body, active="about",
        torvik=True, path="women/about.html", jsonld=website_jsonld(),
        section="women", counterpart="../about.html",
        asset_prefix="../",
        desc="How Ten Deep works: the methodology behind its "
             "lineup-based NCAA women's basketball ratings — as-played "
             "vs full-strength, player values, and the gap."))


# ------------------------------------------------------- sitemap/robots

def build_sitemap():
    """One sitemap for the whole site: men's pages at the root plus the
    women's pages under women/, each with its own section's build date."""
    def entries(raw, prefix):
        lastmod = raw["meta"]["generated_at"][:10]  # build date (CT)
        paths = [prefix, prefix + "players.html", prefix + "gaps.html",
                 prefix + "about.html"] + [
            prefix + f"teams/{slugify(t['team'])}.html"
            for t in raw["teams"]]
        return [(p, lastmod) for p in paths]
    all_entries = entries(MEN_RAW, "") + entries(WOMEN_RAW, "women/")
    items = "\n".join(
        f"  <url><loc>{CANONICAL_BASE}{p}</loc>"
        f"<lastmod>{lm}</lastmod></url>"
        for p, lm in all_entries)
    for relpath, content in (
            ("sitemap.xml",
             '<?xml version="1.0" encoding="UTF-8"?>\n'
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
             f"{items}\n</urlset>\n"),
            ("robots.txt",
             "User-agent: *\nAllow: /\n\n"
             "Sitemap: https://tendeep.net/sitemap.xml\n")):
        with open(os.path.join(ROOT, relpath), "w", encoding="utf-8") as f:
            f.write(content)


# ----------------------------------------------------------------- main

def build_section(cfg, raw, data_dir, about_builder):
    activate(cfg, raw)
    os.makedirs(os.path.join(ROOT, cfg["out"], "teams"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, cfg["out"], "data"), exist_ok=True)
    for name in ("teams.json", "teams.csv", "players.json", "players.csv",
                 "clutch.json", "trends.json", "scouting.json"):
        shutil.copyfile(os.path.join(data_dir, name),
                        os.path.join(ROOT, cfg["out"], "data", name))
    build_index()
    build_players()
    build_gaps()
    about_builder()
    build_team_pages()
    print(f"Built {cfg['section']}: {len(TEAMS)} teams, "
          f"{len(TOP100)} top players, "
          f"data through {META['coverage_through']}")


def main():
    shutil.copyfile(os.path.join(ROOT, "assets", "og-image.png"),
                    os.path.join(ROOT, "og-image.png"))
    build_section(MEN_CFG, MEN_RAW, DATA_DIR, build_about)
    build_section(WOMEN_CFG, WOMEN_RAW, WOMEN_DATA_DIR, build_about_women)
    build_sitemap()


if __name__ == "__main__":
    main()
