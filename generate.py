#!/usr/bin/env python3
"""Ten Deep — static site generator.

Reads site-data/ (meta.json, teams.json, players.json, gaps.json,
lineups.json) and emits the static site at the repo root:
index.html, players.html, gaps.html, about.html, teams/<slug>.html,
plus data/ downloads. Plain static HTML/CSS/JS, no dependencies
beyond the Python standard library.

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


META = load("meta.json")
TEAMS = load("teams.json")
PLAYERS = load("players.json")
GAPS = load("gaps.json")
LINEUPS = load("lineups.json")

COVERAGE = long_date(META["coverage_through"])
_gen = datetime.fromisoformat(META["generated_at"]).astimezone(CT)
BUILT = (f"{_gen.strftime('%B %-d, %Y')}, "
         f"{_gen.strftime('%-I:%M %p')} CT")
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
    roster.sort(key=lambda p: (-p["value"], -p["possessions"], p["name"]))

TOP100 = sorted(
    (p for p in PLAYERS if p["possessions"] >= TOP100_MIN_POSSESSIONS),
    key=lambda p: (-p["value"], -p["possessions"], p["name"]),
)[:100]

CONFS = sorted({t["conf"] for t in TEAMS})


def team_link(name, prefix=""):
    return f'<a href="{prefix}teams/{SLUGS[name]}.html">{esc(name)}</a>'


CANONICAL_BASE = "https://tendeep.net/"
OG_IMAGE = "https://tendeep.net/og-image.png"

WEBSITE_JSONLD = """<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "WebSite",
 "name": "Ten Deep", "url": "https://tendeep.net/",
 "description": "NCAA men's basketball ratings built from five-man lineup data: every Division I team rated as-played and at full strength, and a value for every player."}
</script>"""

INDEX_JSONLD = """<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
 {"@type": "WebSite", "name": "Ten Deep", "url": "https://tendeep.net/",
  "description": "NCAA men's basketball ratings built from five-man lineup data: every Division I team rated as-played and at full strength, and a value for every player."},
 {"@type": "Dataset", "name": "Ten Deep NCAA men's basketball ratings",
  "description": "Team ratings (as-played and full-strength), player values, full-strength gaps and lineup data for all 365 Division I teams, built from five-man lineup data and updated nightly. Free to use with credit to Ten Deep.",
  "url": "https://tendeep.net/",
  "creator": {"@type": "Organization", "name": "Ten Deep",
              "url": "https://tendeep.net/"},
  "publisher": {"@type": "Organization", "name": "Ten Deep",
                "url": "https://tendeep.net/"},
  "keywords": "NCAA, college basketball, team ratings, player ratings, lineup data",
  "distribution": [
    {"@type": "DataDownload", "encodingFormat": "application/json",
     "contentUrl": "https://tendeep.net/data/teams.json"},
    {"@type": "DataDownload", "encodingFormat": "text/csv",
     "contentUrl": "https://tendeep.net/data/teams.csv"},
    {"@type": "DataDownload", "encodingFormat": "application/json",
     "contentUrl": "https://tendeep.net/data/players.json"},
    {"@type": "DataDownload", "encodingFormat": "text/csv",
     "contentUrl": "https://tendeep.net/data/players.csv"}]}]}
</script>"""


def page(title, body, active="", prefix="", torvik=False, desc="",
         path="", jsonld=""):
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
{jsonld}<link rel="icon" type="image/png" sizes="32x32" href="{prefix}assets/favicon-violet-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="{prefix}assets/favicon-violet-16.png">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a href="{prefix}index.html"><img class="lockup" src="{prefix}assets/lockup-horizontal-violet.svg" alt="Ten Deep"></a>
    <nav class="site-nav">
        {nav_html}
    </nav>
  </div>
</header>
<main>
  <div class="wrap">
{body}
  </div>
</main>
<footer class="site-footer">
  <div class="wrap">
    <img class="mark" src="{prefix}assets/mark-violet.svg" alt="Ten Deep">
    <div>
      <p>{FOOTER_LINE}</p>
      {credit}<p>Ten Deep — college basketball, rated by the lineups that actually play.</p>
    </div>
  </div>
</footer>
</body>
</html>
"""


def write(relpath, content):
    path = os.path.join(ROOT, relpath)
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
    <div class="downloads">
      <h2>Downloads</h2>
      <p>The full data behind this page, free to use with credit to Ten Deep:</p>
      <ul>
        <li><a href="data/teams.json">teams.json</a> &middot; <a href="data/teams.csv">teams.csv</a></li>
        <li><a href="data/players.json">players.json</a> &middot; <a href="data/players.csv">players.csv</a></li>
      </ul>
    </div>
{INDEX_JS}"""
    write("index.html", page(
        "Ten Deep — NCAA Men's Basketball Team Ratings", body,
        active="rankings", torvik=True, path="", jsonld=INDEX_JSONLD,
        desc="NCAA men's basketball team ratings built from five-man "
             "lineup data — all 365 Division I teams rated as-played "
             "and at full strength, updated nightly."))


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
    contribution to his team's scoring margin per 100 possessions, compared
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
        "Ten Deep — Top 100 Players", body, active="players",
        path="players.html",
        desc="The Top 100 players in NCAA men's basketball, rated by "
             "Ten Deep from five-man lineup data: value per 100 "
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
        "Ten Deep — The Gap", body, active="gaps", path="gaps.html",
        desc="The Ten Deep full-strength gap: which NCAA men's "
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


def lineup_list(entries, kind):
    items = []
    for e in entries:
        names = ", ".join(esc(n) for n in e["players"])
        items.append(
            f'<p class="lineup">{names}<br>'
            f'<span class="meta">{fmt_int(e["poss"])} possessions &middot; '
            f'net {fmt_rating(e["net"])} per 100</span></p>'
        )
    return (f"<h3>{kind}</h3>\n" + "\n".join(items)) if items else ""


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
                + lineup_list(lu.get("best", []), "Best lineups")
                + lineup_list(lu.get("worst", []), "Worst lineups")
            )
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
    <p><a href="../index.html">&larr; All teams</a></p>"""
        write(f"teams/{SLUGS[name]}.html", page(
            f"{name} Basketball — Ten Deep", body, prefix="../",
            torvik=True, path=f"teams/{SLUGS[name]}.html",
            desc=f"{name} basketball — Ten Deep rating, roster, best "
                 f"& worst lineups, 2026-27: as-played and "
                 f"full-strength ratings and player values."))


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
    <div class="downloads">
      <h2>Downloads</h2>
      <p>The data behind the site, free to use with credit to Ten Deep:</p>
      <ul>
        <li><a href="data/teams.json">teams.json</a> &middot; <a href="data/teams.csv">teams.csv</a></li>
        <li><a href="data/players.json">players.json</a> &middot; <a href="data/players.csv">players.csv</a></li>
      </ul>
    </div>"""
    write("about.html", page(
        "Ten Deep — About", body, active="about", torvik=True,
        path="about.html", jsonld=WEBSITE_JSONLD,
        desc="How Ten Deep works: the methodology behind its "
             "lineup-based NCAA men's basketball ratings — as-played "
             "vs full-strength, player values, and the gap."))


# ------------------------------------------------------- sitemap/robots

def build_sitemap():
    lastmod = META["generated_at"][:10]  # build date (America/Chicago)
    paths = ["", "players.html", "gaps.html", "about.html"] + [
        f"teams/{SLUGS[t['team']]}.html" for t in TEAMS]
    items = "\n".join(
        f"  <url><loc>{CANONICAL_BASE}{p}</loc>"
        f"<lastmod>{lastmod}</lastmod></url>"
        for p in paths)
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{items}\n</urlset>\n")
    write("robots.txt",
          "User-agent: *\nAllow: /\n\n"
          "Sitemap: https://tendeep.net/sitemap.xml\n")


# ----------------------------------------------------------------- main

def main():
    os.makedirs(OUT_TEAMS, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    for name in ("teams.json", "teams.csv", "players.json", "players.csv"):
        shutil.copyfile(os.path.join(DATA_DIR, name),
                        os.path.join(ROOT, "data", name))
    shutil.copyfile(os.path.join(ROOT, "assets", "og-image.png"),
                    os.path.join(ROOT, "og-image.png"))
    build_index()
    build_players()
    build_gaps()
    build_about()
    build_team_pages()
    build_sitemap()
    print(f"Built site: {len(TEAMS)} teams, {len(TOP100)} top players, "
          f"data through {META['coverage_through']}")


if __name__ == "__main__":
    main()
