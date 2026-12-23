#!/usr/bin/env python3
"""Render the use-case register as a small static multi-page site.

Read-only: no similarity/ML, just the shared-theme/taxonomy/standards-gap/
explicit-link signals already in the schema, plus a word-frequency count
over submitters' own narrative text (no model). Meant to be regenerated
by a scheduled GitHub Action and published to GitHub Pages -- see
docs/dashboard.md.

Visual language deliberately matches terms.sfractal.com (WG0's own
terminology site, FG-TIDA-WG0-083) -- same dark base/primary/secondary/
accent tokens, same plain system font, same small corner radius -- so
the two public WG0 tools read as siblings, not competing products.

Writes several HTML files (one per tab, plus one per Working Group) into
the same directory as --out, sharing one nav bar -- a real dashboard with
separate views for separate jobs (a glance, a reviewer's queue, a WG
lead's backlog, browsing, the raw register), not one long page everyone
scrolls through regardless of why they came.

Usage: python scripts/generate_dashboard.py --out dashboard/index.html
"""

import argparse
import html
import os
import re
import sqlite3
import sys
from pathlib import Path

from _env import db_path
import _curation as curation

SCOPE_LABEL_DEFS = {
    "in": "this claim depends on agent identity, authority, delegation or behavioural enforcement",
    "out": "doesn't need an autonomous agent to exist -- an existing mechanism already covers it",
    "mixed": "this use case has at least one in-scope claim and at least one out-of-scope claim",
    "not_yet_actionable": "a real mechanism, but no currently chartered Working Group covers it yet",
}
STATUS_LABEL_DEFS = {
    "new": "just submitted, not yet looked at",
    "needs_review": "a reviewer has looked but not finished mapping",
    "mapped": "theme, working group and taxonomy links are set",
    "wg_input": "handed to a working group as input",
    "parked": "valid, but not actionable right now",
    "closed": "done, or the underlying GitHub issue was closed as invalid",
}

NAV = [
    ("index.html", "Overview"),
    ("reviewers.html", "For Reviewers"),
    ("working-groups.html", "By Working Group"),
    ("browse.html", "Browse"),
    ("all-use-cases.html", "All Use Cases"),
]

# Tokens pulled directly from terms.sfractal.com's own stylesheet (dark
# theme), not approximated from a screenshot -- see commit message.
# One accent family, not a chart-rainbow: primary blue does most of the
# work, gold and teal are used sparingly, and chart series are tonal
# variants of the same three hues rather than ten unrelated colors.
ACCENTS = ["#6DB3E8", "#F7CB15", "#009CD5", "#3D7AB0", "#C9A227", "#5FCFE0"]

CSS = """
:root {
  --bg: oklch(30.33% .016 252.42);
  --panel: oklch(25.26% .014 253.1);
  --line: oklch(20.15% .012 254.09);
  --text: oklch(97.8% .029 256.847);
  --text-soft: oklch(70% .02 256);
  --primary: #6DB3E8; --secondary: #F7CB15; --accent: #009CD5;
  --in: #4FB477; --in-soft: rgba(79,180,119,0.14);
  --out: #E0645A; --out-soft: rgba(224,100,90,0.14);
  --mixed: #F7CB15; --mixed-soft: rgba(247,203,21,0.14);
  --radius: 0.25rem;
}
* { box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  margin: 0; padding: 0 2rem 3rem 2rem; color: var(--text); background: var(--bg); font-size: 15px; }
.page { max-width: 1180px; margin: 0 auto; }
h1 { font-weight: 700; color: var(--text); margin-bottom: 0.3rem; font-size: 1.7rem; }
h2, h3 { color: var(--text); font-weight: 700; }
.subtitle { color: var(--text-soft); margin-top: 0; font-size: 0.92rem; line-height: 1.5; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.8rem; margin: 1.3rem 0; }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 0.9rem 1.2rem; }
.card .value { font-size: 1.9rem; font-weight: 700; color: var(--text); line-height: 1.1; font-variant-numeric: tabular-nums; }
.card .value.in { color: var(--in); } .card .value.out { color: var(--out); } .card .value.mixed { color: var(--mixed); }
.card .label { color: var(--text-soft); font-size: 0.76rem; margin-top: 0.35rem; }
table { border-collapse: collapse; width: 100%; margin-bottom: 1.8rem; background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; }
th, td { text-align: left; padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--line); font-size: 0.87rem; }
th { background: var(--line); color: var(--text-soft); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.03em; }
tr:last-child td { border-bottom: none; }
a { color: var(--primary); }
a:hover { color: var(--accent); }
.pipeline { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0.7rem; margin: 1.3rem 0; }
.pstep { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 0.8rem 0.9rem; font-size: 0.83rem; color: var(--text-soft); }
.pstep b { display: block; margin-bottom: 0.3rem; font-size: 0.9rem; color: var(--text); }
.pstep .hidden-tag { display: inline-block; font-size: 0.66rem; font-weight: 600; text-transform: uppercase;
  background: var(--line); color: var(--text-soft); border-radius: var(--radius); padding: 0.1rem 0.4rem; margin-top: 0.5rem; }
.bars { margin: 0.8rem 0 1rem 0; }
.bar-row { display: grid; grid-template-columns: 150px 1fr 36px; align-items: center; gap: 0.6rem; margin-bottom: 0.5rem; font-size: 0.86rem; }
.bar-track { height: 8px; background: var(--line); border-radius: var(--radius); overflow: hidden; }
.bar-fill { height: 100%; }
.bar-fill.in { background: var(--in); } .bar-fill.out { background: var(--out); } .bar-fill.mixed { background: var(--mixed); }
.pill { font-size: 0.72rem; font-weight: 600; padding: 0.15rem 0.5rem; border-radius: var(--radius); display: inline-block; }
.pill.in { background: var(--in-soft); color: var(--in); } .pill.out { background: var(--out-soft); color: var(--out); }
.pill.mixed { background: var(--mixed-soft); color: #cfa600; } .pill.status { background: var(--line); color: var(--text-soft); }
.legend { display: flex; flex-wrap: wrap; gap: 0.4rem 0.8rem; margin: 0.8rem 0; font-size: 0.84rem; color: var(--text-soft); }
.legend-item { display: flex; align-items: baseline; gap: 0.4rem; }
.legend-item .pill { flex-shrink: 0; }
.distribution-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; align-items: start; margin: 1rem 0; }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 1.1rem 1.3rem; }
.donut-wrap { display: flex; align-items: center; gap: 1.3rem; flex-wrap: wrap; }
.donut { border-radius: 50%; position: relative; flex-shrink: 0; }
.donut-hole { background: var(--panel); border-radius: 50%; position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; justify-content: center;
  font-weight: 700; font-size: 1.3rem; color: var(--text); }
.donut-hole span { font-weight: 400; font-size: 0.66rem; color: var(--text-soft); }
.donut-legend { display: flex; flex-direction: column; gap: 0.35rem; font-size: 0.84rem; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
.legend-count { color: var(--text-soft); }
@media (max-width: 760px) { .distribution-grid { grid-template-columns: 1fr; } }
.alert-panel { background: var(--panel); border: 1px solid var(--line); border-left: 3px solid var(--out); border-radius: var(--radius); padding: 1rem 1.3rem; margin: 0.8rem 0 1.3rem 0; }
.alert-panel.clear { border-left-color: var(--in); }
.alert-panel.neutral { border-left-color: var(--text-soft); }
.alert-panel.new { border-left-color: var(--primary); }
.alert-head { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.8rem; }
.alert-badge { background: var(--out); color: #1a1f2b; font-weight: 700; font-size: 0.82rem; border-radius: var(--radius);
  min-width: 1.6rem; height: 1.6rem; display: flex; align-items: center; justify-content: center; padding: 0 0.4rem; }
.alert-panel.clear .alert-badge { background: var(--in); }
.alert-panel.neutral .alert-badge { background: var(--text-soft); }
.alert-panel.new .alert-badge { background: var(--primary); }
.alert-title { font-weight: 700; letter-spacing: 0.02em; text-transform: uppercase; font-size: 0.8rem; color: var(--text-soft); }
.alert-list { display: flex; flex-direction: column; gap: 0.4rem; }
.alert-item { display: flex; gap: 0.6rem; align-items: baseline; font-size: 0.88rem; background: var(--line);
  border-radius: var(--radius); padding: 0.5rem 0.75rem; text-decoration: none; color: var(--text); }
a.alert-item:hover { background: #263347; }
.alert-item .issue { font-weight: 700; color: var(--primary); flex-shrink: 0; }
.bubble-cluster { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 1.3rem 1.8rem; margin: 1rem 0; }
.bubble-item { display: flex; flex-direction: column; align-items: center; gap: 0.5rem; max-width: 170px; }
.bubble { border-radius: 50%; display: flex; align-items: center; justify-content: center; color: #1a1f2b;
  font-weight: 700; font-size: 1.2rem; flex-shrink: 0; }
.bubble-label { text-align: center; font-size: 0.84rem; font-weight: 600; color: var(--text); }
.bubble-link { text-decoration: none; }
.chip-group { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.6rem 0 1rem 0; }
.chip { display: inline-flex; align-items: baseline; gap: 0.3rem; background: var(--line); border: 1px solid var(--line);
  border-radius: var(--radius); padding: 0.25rem 0.6rem; font-size: 0.8rem; color: var(--text); text-decoration: none; max-width: 260px; }
.chip .n { font-weight: 700; color: var(--primary); flex-shrink: 0; }
.chip .t { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-soft); }
.chip:hover { border-color: var(--primary); }
.chip:hover .t { color: var(--text); }
details.legend-toggle summary { cursor: pointer; font-weight: 600; color: var(--text-soft); margin: 0.8rem 0 0.4rem 0; font-size: 0.88rem; }
details.legend-toggle summary:hover { color: var(--text); }
.navbar { background: var(--panel); border-bottom: 1px solid var(--line); margin-bottom: 1.3rem; }
.navbar-inner { max-width: 1180px; margin: 0 auto; display: flex; flex-wrap: wrap; align-items: center; padding: 0 2rem; }
.navbar-brand { color: var(--text); font-weight: 700; font-size: 0.95rem;
  padding: 0.9rem 1.1rem 0.9rem 0; text-decoration: none; }
.navbar-links { display: flex; flex-wrap: wrap; }
.navbar a.navlink { color: var(--text-soft); text-decoration: none; font-size: 0.86rem; font-weight: 600;
  padding: 0.9rem 0.85rem; display: inline-block; border-bottom: 2px solid transparent; }
.navbar a.navlink:hover { color: var(--text); }
.navbar a.navlink.active { color: var(--text); border-bottom-color: var(--primary); }
.subnav { display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.7rem 0 1.3rem 0; }
.subnav a { text-decoration: none; background: var(--panel); border: 1px solid var(--line); color: var(--text-soft);
  font-size: 0.84rem; font-weight: 600; padding: 0.45rem 0.9rem; border-radius: var(--radius); }
.subnav a.active { color: var(--text); border-color: var(--primary); }
.subnav a:hover { color: var(--text); }
.wordcloud { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.45rem 0.85rem; padding: 0.8rem 0.3rem; justify-content: center; }
.wordcloud a { font-weight: 700; line-height: 1; text-decoration: none; }
.wordcloud a:hover { text-decoration: underline; }
"""


def esc(value):
    return html.escape(str(value)) if value is not None else ""


def render_nav(active):
    links = "".join(
        f'<a class="navlink{" active" if f == active else ""}" href="{f}">{esc(label)}</a>'
        for f, label in NAV
    )
    return (
        '<div class="navbar"><div class="navbar-inner">'
        '<span class="navbar-brand">FG-TIDA WG0</span>'
        f'<div class="navbar-links">{links}</div>'
        '</div></div>'
    )


def page_shell(title, active, body):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(title)} -- FG-TIDA Use-Case Register</title>
<style>{CSS}</style>
</head>
<body>
{render_nav(active)}
<div class="page">
{body}
</div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Data access
# ---------------------------------------------------------------------------

def fetch_use_cases(conn):
    return conn.execute(
        """SELECT github_issue_number, title, github_issue_url, review_status, priority
           FROM use_cases ORDER BY github_issue_number"""
    ).fetchall()


def fetch_scope_rollups(conn):
    """{github_issue_number: rollup} for every use case with at least one
    settled claim. See _curation.rollup_scope for the rollup rule."""
    rows = conn.execute("SELECT id, github_issue_number FROM use_cases").fetchall()
    out = {}
    for use_case_id, issue_number in rows:
        rollup = curation.rollup_scope(conn, use_case_id)
        if rollup is not None:
            out[issue_number] = rollup
    return out


def fetch_flagged_claims(conn):
    """Claims awaiting a second reviewer (first read was out/not_yet_actionable,
    no second read yet) -- see _curation.claims_awaiting_second_look."""
    return curation.claims_awaiting_second_look(conn)


def fetch_unmapped(conn):
    return conn.execute(
        """SELECT uc.github_issue_number, uc.title, uc.github_issue_url FROM use_cases uc
           WHERE uc.id NOT IN (SELECT use_case_id FROM use_case_theme_links)
             AND uc.id NOT IN (SELECT use_case_id FROM use_case_working_group_links)
           ORDER BY uc.github_issue_number"""
    ).fetchall()


def fetch_grouped(conn, group_table, group_name_col, group_id_col, link_table, link_col):
    rows = conn.execute(
        f"""SELECT g.{group_name_col}, uc.github_issue_number, uc.title, uc.github_issue_url
            FROM {group_table} g
            JOIN {link_table} l ON l.{group_id_col} = g.id
            JOIN use_cases uc ON uc.id = l.{link_col}
            ORDER BY g.{group_name_col}, uc.github_issue_number"""
    ).fetchall()
    grouped = {}
    for name, issue_number, title, url in rows:
        grouped.setdefault(name, []).append((issue_number, title, url))
    return grouped


def fetch_candidate_taxonomy_terms(conn):
    return conn.execute(
        "SELECT term, definition FROM taxonomy_terms WHERE status = 'candidate' ORDER BY term"
    ).fetchall()


def fetch_explicit_related(conn):
    return conn.execute(
        """SELECT a.github_issue_number, a.title, b.github_issue_number, b.title
           FROM related_use_case_links l
           JOIN use_cases a ON a.id = l.use_case_id_a
           JOIN use_cases b ON b.id = l.use_case_id_b"""
    ).fetchall()


DISTRIBUTION_PALETTE = ACCENTS


def fetch_sector_distribution(conn):
    """Section 1, 'Sector' -- a submission can tick more than one, so
    counts are per-tick, not per-submission; they don't need to sum to
    the number of use cases. Sourced from the submitter's own form, same
    deterministic extraction as the theme/taxonomy triage signal."""
    rows = conn.execute(
        "SELECT sectors_ticked FROM use_case_submission_fields WHERE sectors_ticked IS NOT NULL"
    ).fetchall()
    counts = {}
    for (raw,) in rows:
        for sector in raw.split(", "):
            counts[sector] = counts.get(sector, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])


def fetch_theme_distribution(conn):
    """Section 4's marked Primary theme -- one per submission (mutually
    exclusive), unlike sector above, so this is a true parts-of-a-whole
    breakdown. Submissions with no primary ticked are left out, not
    bucketed as 'none', to keep the chart reading as what was actually
    declared."""
    rows = conn.execute(
        "SELECT theme_primary, COUNT(*) FROM use_case_submission_fields "
        "WHERE theme_primary IS NOT NULL AND theme_primary != '' "
        "GROUP BY theme_primary ORDER BY COUNT(*) DESC"
    ).fetchall()
    return [(theme, n) for theme, n in rows]


def fetch_wg_distribution(conn):
    """How many use cases are tagged to each chartered Working Group, split
    primary vs. secondary -- excludes WG0 itself, since this register is
    WG0's own output, not something routed to it. One use case can count
    toward more than one WG (a secondary tag), so totals here don't sum to
    the number of use cases routed."""
    rows = conn.execute(
        """SELECT wg.slug, wg.name, l.role, COUNT(*)
           FROM use_case_working_group_links l
           JOIN working_groups wg ON wg.id = l.working_group_id
           WHERE wg.slug != 'wg0-uct'
           GROUP BY wg.slug, wg.name, l.role"""
    ).fetchall()
    by_wg = {}
    for slug, name, role, n in rows:
        counts = by_wg.setdefault(slug, {"name": name, "primary": 0, "secondary": 0})
        counts[role or "secondary"] += n
    out = [(slug, c["name"], c["primary"], c["secondary"]) for slug, c in by_wg.items()]
    out.sort(key=lambda row: -(row[2] + row[3]))
    return out


def fetch_triage_signal(conn):
    """Unreviewed use cases where the submitter's own form shows no
    taxonomy role AND no theme ticked -- a cheap, deterministic prompt to
    look closer, never an automated verdict (see extract_submission_fields.py).
    Only surfaced for use cases not yet reviewed, so it never second-guesses
    a human's completed read."""
    return conn.execute(
        """SELECT uc.github_issue_number, uc.title, uc.github_issue_url
           FROM use_cases uc
           JOIN use_case_submission_fields f ON f.use_case_id = uc.id
           WHERE (f.taxonomy_roles_ticked IS NULL OR f.taxonomy_roles_ticked = '')
             AND (f.themes_ticked IS NULL OR f.themes_ticked = '')
             AND uc.id NOT IN (
                 SELECT use_case_id FROM use_case_claims WHERE reviewer_verdict IS NOT NULL
             )
           ORDER BY uc.github_issue_number"""
    ).fetchall()


STOPWORDS = set("""
a about above across after again against all almost also although always am among an and
another any anyone anything anywhere are around as at back be because been before being
below between both but by came can cannot come comes could did do does doing done down
during each either else enough even ever every everyone everything few for from further
had has have having he her here hers herself him himself his how however i if in into is
it its itself just like made many may me might more most much must my myself near need
neither no nor not now of off often on once one only onto or other others our ours
ourselves out over own rather same she should since so some somehow someone something
still such than that the their theirs them themselves then there therefore these they
this those though through thus to too toward under until up upon us use used uses using
very was we were what whatever when whenever where whether which while who whoever whole
whom whose why will with within without would yet you your yours yourself yourselves
case cases issue issues claim claims section also still per via into required optional
tick ticks ticked specify replace placeholder complete every field describe write example
applicable moment party parties involved relevant title contact organization sector
submitting name email yes required justification primary theme themes
""".split())


def extract_narrative_text(body):
    """Pull just the free-prose answers (not the template's own headings,
    checkbox labels or instructions) out of a use-case body -- so word
    frequency reflects what a submitter actually wrote, not the template
    boilerplate every single submission repeats verbatim."""
    if not body:
        return ""
    fields = ["Plain language description", "Problem encountered", "Residual gap",
              "Decision required", "Current mitigation"]
    out = []
    for label in fields:
        m = re.search(rf"\*\*{re.escape(label)}\*\*[^:]*:\s*(.*?)(?=\n\*\*|\n##|\Z)", body, re.S)
        if m:
            out.append(m.group(1))
    return " ".join(out)


def fetch_term_frequency(conn, limit=40):
    """Word frequency across submitters' own narrative text (not reviewer
    notes) -- no model, just counting. A live signal for the terminology
    workstream: words that actually recur across independent submissions
    are exactly the candidate-term material the TTR/TSG need, each one
    traceable back to the real issues that used it."""
    rows = conn.execute("SELECT github_issue_number, title, body FROM use_cases").fetchall()
    counts = {}
    examples = {}
    for issue_number, title, body in rows:
        text = (title + " " + extract_narrative_text(body)).lower()
        seen_in_this_doc = set()
        for word in re.findall(r"[a-z][a-z-]{3,}", text):
            word = word.strip("-")
            if word in STOPWORDS or len(word) < 4:
                continue
            if word not in seen_in_this_doc:
                counts[word] = counts.get(word, 0) + 1
                examples.setdefault(word, []).append(issue_number)
                seen_in_this_doc.add(word)
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])[:limit]
    return [(word, n, examples[word][:5]) for word, n in ranked]


def render_wordcloud(data):
    """Each word links to the use cases it actually came from (the first
    few, as a 'search all use cases mentioning this' stand-in) -- a word
    cloud that points back to evidence, not just decoration."""
    if not data:
        return '<p class="empty">Not enough submissions yet to compute this.</p>'
    max_n = max(n for _, n, _ in data)
    min_n = min(n for _, n, _ in data)
    spread = max(max_n - min_n, 1)
    spans = []
    for i, (word, n, example_issues) in enumerate(data):
        size = 0.8 + 1.7 * ((n - min_n) / spread)
        color = ACCENTS[i % len(ACCENTS)]
        href = f"all-use-cases.html#issue-{example_issues[0]}" if example_issues else "all-use-cases.html"
        title_attr = f"{n} submission{'s' if n != 1 else ''}, e.g. #{', #'.join(str(x) for x in example_issues)}"
        spans.append(
            f'<a href="{esc(href)}" style="font-size:{size:.2f}rem;color:{color}" title="{esc(title_attr)}">{esc(word)}</a>'
        )
    return f'<div class="wordcloud">{"".join(spans)}</div>'


# ---------------------------------------------------------------------------
# Shared renderers
# ---------------------------------------------------------------------------

def render_cards(conn, scope_rollups):
    total = conn.execute("SELECT COUNT(*) FROM use_cases").fetchone()[0]
    themes_supported = conn.execute(
        "SELECT COUNT(DISTINCT theme_id) FROM use_case_theme_links"
    ).fetchone()[0]
    gaps = conn.execute("SELECT COUNT(*) FROM standards_gaps").fetchone()[0]
    wgs_engaged = conn.execute(
        "SELECT COUNT(DISTINCT working_group_id) FROM use_case_working_group_links"
    ).fetchone()[0]

    reviewed = len(scope_rollups)
    in_scope = sum(1 for v in scope_rollups.values() if v == "in")
    out_scope = sum(1 for v in scope_rollups.values() if v == "out")
    mixed = sum(1 for v in scope_rollups.values() if v == "mixed")

    cards = [
        ("Total use cases", total, ""),
        ("Use cases reviewed", reviewed, ""),
        ("In scope", in_scope, "in"),
        ("Out of scope", out_scope, "out"),
        ("Mixed", mixed, "mixed"),
        ("Working groups engaged", wgs_engaged, ""),
    ]
    items = "".join(
        f'<div class="card"><div class="value {cls}">{value}</div><div class="label">{esc(label)}</div></div>'
        for label, value, cls in cards
    )
    extra = f'<div class="card"><div class="value">{themes_supported}</div><div class="label">Themes with support</div></div>' \
            f'<div class="card"><div class="value">{gaps}</div><div class="label">Standards gaps identified</div></div>'
    return f'<div class="cards">{items}{extra}</div>'


def render_pipeline():
    steps = [
        ("01", "Submit", "Any GitHub issue against the template. Nobody is turned away before review.", None),
        ("02", "Auto-classify", "Splits the submission into claims and scores each one against a WG-fit test, in scope / out / not yet actionable, with a confidence level.", "Hidden from reviewer"),
        ("03", "Reviewer (blind)", "Applies the structural-mechanism and WG-fit tests independently, claim by claim, before seeing the classifier's guess.", None),
        ("04", "Reveal & second look", "The machine's guess is shown only now. A claim can't close as out of scope / not yet actionable on one read alone.", None),
        ("05", "Route to WG", "In-scope claims are tagged to a theme and a primary/secondary working group.", None),
    ]
    cells = []
    for num, title, body, tag in steps:
        tag_html = f'<span class="hidden-tag">{esc(tag)}</span>' if tag else ""
        cells.append(f'<div class="pstep"><b>{esc(num)}&nbsp;&middot;&nbsp;{esc(title)}</b>{body}{tag_html}</div>')
    return f'<div class="pipeline">{"".join(cells)}</div>'


def render_scope_bars(scope_rollups):
    reviewed = len(scope_rollups)
    if reviewed == 0:
        return '<p class="empty">No use cases reviewed yet.</p>'
    counts = {"in": 0, "out": 0, "mixed": 0}
    for v in scope_rollups.values():
        counts[v if v in counts else "mixed"] = counts.get(v if v in counts else "mixed", 0) + 1
    rows = []
    for key, label in (("in", "In scope"), ("out", "Out of scope"), ("mixed", "Mixed")):
        n = counts[key]
        pct = round(100 * n / reviewed) if reviewed else 0
        rows.append(
            f'<div class="bar-row"><div>{esc(label)}</div>'
            f'<div class="bar-track"><div class="bar-fill {key}" style="width:{pct}%"></div></div>'
            f'<div>{n}</div></div>'
        )
    return f'<div class="bars">{"".join(rows)}</div><p class="subtitle">{reviewed} use cases reviewed so far, out of the full register.</p>'


SCOPE_CSS_CLASS = {"in": "in", "out": "out", "mixed": "mixed", "not_yet_actionable": "mixed"}


def render_legend():
    items = []
    for key, defn in SCOPE_LABEL_DEFS.items():
        items.append(f'<div class="legend-item"><span class="pill {SCOPE_CSS_CLASS.get(key, "status")}">scope: {esc(key)}</span> {esc(defn)}</div>')
    for key, defn in STATUS_LABEL_DEFS.items():
        items.append(f'<div class="legend-item"><span class="pill status">status: {esc(key)}</span> {esc(defn)}</div>')
    return f'<div class="legend">{"".join(items)}</div>'


def render_donut(data, size=170, thickness=38):
    """A parts-of-a-whole donut built from a single CSS conic-gradient --
    no JS, no SVG, no chart library, consistent with the rest of this
    static page."""
    total = sum(n for _, n in data)
    if total == 0:
        return '<p class="empty">Nothing to show yet.</p>'
    stops = []
    acc = 0.0
    legend_items = []
    for i, (label, n) in enumerate(data):
        color = DISTRIBUTION_PALETTE[i % len(DISTRIBUTION_PALETTE)]
        start_pct = 100 * acc / total
        acc += n
        end_pct = 100 * acc / total
        stops.append(f"{color} {start_pct:.2f}% {end_pct:.2f}%")
        pct = round(100 * n / total)
        legend_items.append(
            f'<div class="legend-item"><span class="dot" style="background:{color}"></span>'
            f'{esc(label)} <span class="legend-count">{n} &middot; {pct}%</span></div>'
        )
    gradient = ", ".join(stops)
    hole = size - 2 * thickness
    return (
        f'<div class="donut-wrap">'
        f'<div class="donut" style="width:{size}px;height:{size}px;'
        f'background:conic-gradient({gradient});">'
        f'<div class="donut-hole" style="width:{hole}px;height:{hole}px;">{total}<span>total</span></div>'
        f'</div>'
        f'<div class="donut-legend">{"".join(legend_items)}</div>'
        f'</div>'
    )


def render_wg_bubbles(data, max_diameter=140, min_diameter=56, linked=False):
    """Bubble cluster, size by total use cases tagged (primary + secondary)
    -- borrowed from a 'size = volume' bubble-chart idiom, pure CSS, no
    chart library, consistent with the rest of this static page. When
    `linked`, each bubble jumps to that WG's own page."""
    if not data:
        return '<p class="empty">No Working Group routing yet.</p>'
    max_total = max(p + s for _slug, _name, p, s in data)
    bubbles = []
    for i, (slug, name, primary, secondary) in enumerate(data):
        total = primary + secondary
        color = DISTRIBUTION_PALETTE[i % len(DISTRIBUTION_PALETTE)]
        diameter = min_diameter + (max_diameter - min_diameter) * ((total / max_total) ** 0.5) if max_total else min_diameter
        bubble_html = (
            f'<div class="bubble" style="width:{diameter:.0f}px;height:{diameter:.0f}px;background:{color}">{total}</div>'
            f'<div class="bubble-label">{esc(name)}<br><span class="legend-count">{primary} primary &middot; {secondary} secondary</span></div>'
        )
        if linked:
            bubbles.append(f'<a class="bubble-item bubble-link" href="working-group-{esc(slug)}.html">{bubble_html}</a>')
        else:
            bubbles.append(f'<div class="bubble-item">{bubble_html}</div>')
    return f'<div class="bubble-cluster">{"".join(bubbles)}</div>'


def render_sector_bars(data):
    """Horizontal bars, not a donut -- a submission can tick several
    sectors, so these counts don't sum to one whole and shouldn't be
    drawn as if they did."""
    if not data:
        return '<p class="empty">Nothing to show yet.</p>'
    max_n = max(n for _, n in data)
    rows = []
    for i, (label, n) in enumerate(data):
        color = DISTRIBUTION_PALETTE[i % len(DISTRIBUTION_PALETTE)]
        pct = round(100 * n / max_n) if max_n else 0
        rows.append(
            f'<div class="bar-row"><div>{esc(label)}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%;background:{color}"></div></div>'
            f'<div>{n}</div></div>'
        )
    return f'<div class="bars">{"".join(rows)}</div>'


def _short(title, max_len=34):
    title = title or ""
    return title if len(title) <= max_len else title[: max_len - 1].rstrip() + "…"


def render_chip_list(rows):
    """Issue number + a short fragment of the title, not a bare number --
    a bare '#42' means nothing to someone who hasn't memorized the
    register. Full title still rides along as a hover tooltip."""
    if not rows:
        return '<p class="empty">None.</p>'
    chips = "".join(
        f'<a class="chip" href="{esc(url)}" title="{esc(title)}">'
        f'<span class="n">#{issue_number}</span><span class="t">{esc(_short(title))}</span></a>'
        for issue_number, title, url, *_rest in rows
    )
    return f'<div class="chip-group">{chips}</div>'


def render_full_table(rows, scope_rollups):
    if not rows:
        return '<p class="empty">None.</p>'
    header = "<tr><th>Issue</th><th>Title</th><th>Status</th><th>Scope</th><th>Priority</th></tr>"
    body_rows = []
    for issue_number, title, url, status, priority in rows:
        scope = scope_rollups.get(issue_number)
        scope_cell = f'<span class="pill {SCOPE_CSS_CLASS.get(scope, "status")}">{esc(scope)}</span>' if scope else '<span class="pill status">unreviewed</span>'
        body_rows.append(
            f'<tr id="issue-{issue_number}"><td><a href="{esc(url)}">#{issue_number}</a></td>'
            f"<td>{esc(title)}</td><td><span class=\"pill status\">{esc(status)}</span></td>"
            f"<td>{scope_cell}</td><td>{esc(priority)}</td></tr>"
        )
    return f"<table>{header}{''.join(body_rows)}</table>"


def render_grouped(grouped):
    if not grouped:
        return '<p class="empty">None.</p>'
    sections = []
    for name, use_cases in grouped.items():
        sections.append(f"<h3>{esc(name)} ({len(use_cases)})</h3>{render_chip_list(use_cases)}")
    return "".join(sections)


def render_related(conn):
    parts = []

    explicit = fetch_explicit_related(conn)
    if explicit:
        items = "".join(
            f"<li>#{a_num} {esc(a_title)} ↔ #{b_num} {esc(b_title)}</li>"
            for a_num, a_title, b_num, b_title in explicit
        )
        parts.append(
            "<h3>Flagged as connected by a reviewer</h3>"
            "<p class=\"subtitle\">A human reviewer explicitly recorded that these two submissions "
            "are the same issue, or close enough that they should be read together -- not an automatic match.</p>"
            f"<ul>{items}</ul>"
        )

    for label, note, group_table, name_col, id_col, link_table, link_col in (
        ("Cite the same prior-art gap", "Both submissions named the same existing standard or body of work as not already solving their problem (Section 7 of the template) -- a hint they may be the same underlying gap seen from two angles.",
         "standards_gaps", "title", "standards_gap_id", "use_case_standards_gap_links", "use_case_id"),
        ("Share a taxonomy term", "Both submissions were tagged with the same candidate taxonomy term during review -- a narrower, reviewer-curated match than sharing a theme (see Browse for theme groupings).",
         "taxonomy_terms", "term", "taxonomy_term_id", "use_case_taxonomy_links", "use_case_id"),
    ):
        grouped = {
            name: uses for name, uses in fetch_grouped(conn, group_table, name_col, id_col, link_table, link_col).items()
            if len(uses) > 1
        }
        if grouped:
            parts.append(f"<h3>{label}</h3><p class=\"subtitle\">{note}</p>{render_grouped(grouped)}")

    return "".join(parts) if parts else '<p class="empty">No related use cases yet.</p>'


def doc_links():
    repo = os.environ.get("GITHUB_REPO", "fg-tida-wg0/use-cases")
    new_issue_url = f"https://github.com/{repo}/issues/new/choose"
    docs_base = f"https://github.com/{repo}/blob/main/use-case-register/docs"
    return {
        "new_issue_url": new_issue_url,
        "reviewer_workflow_url": f"{docs_base}/reviewer-workflow.md",
        "getting_started_url": f"{docs_base}/getting-started-for-reviewers.md",
    }


# ---------------------------------------------------------------------------
# Page: Overview
# ---------------------------------------------------------------------------

def build_overview(conn):
    links = doc_links()
    scope_rollups = fetch_scope_rollups(conn)
    sector_distribution = fetch_sector_distribution(conn)
    theme_distribution = fetch_theme_distribution(conn)
    wg_distribution = fetch_wg_distribution(conn)

    body = f"""
<h1>FG-TIDA Use-Case Register</h1>
<p class="subtitle">Read-only snapshot, rebuilt daily from GitHub Issues + reviewer curation.
Submit a use case via <a href="{esc(links['new_issue_url'])}">GitHub Issues</a>.</p>

{render_cards(conn, scope_rollups)}

<section>
<h2>How a submission gets reviewed</h2>
<p class="subtitle">Intake stays open to everyone. Scope is judged per claim, not per whole submission --
full criteria in <a href="{esc(links['reviewer_workflow_url'])}">the reviewer workflow</a>. Actually
reviewing one? That's a separate view: <a href="reviewers.html">For Reviewers</a>.</p>
{render_pipeline()}
</section>

<section>
<h2>Scope at a glance</h2>
<p class="subtitle">Reviewed use cases only -- not-yet-reviewed ones aren't counted in these shares.</p>
<div class="panel">
{render_scope_bars(scope_rollups)}
<details class="legend-toggle"><summary>What do these labels mean?</summary>
{render_legend()}
</details>
</div>
</section>

<section>
<h2>Sector, theme and Working Group distribution</h2>
<p class="subtitle">Sector and primary theme come from submitters' own forms; Working Group comes from
reviewer routing, not self-report. Click a Working Group's bubble to open its own page.</p>
<div class="distribution-grid">
<div class="panel"><h3>By sector</h3>{render_sector_bars(sector_distribution)}</div>
<div class="panel"><h3>By primary theme</h3>{render_donut(theme_distribution)}</div>
</div>
<div class="panel"><h3>By Working Group</h3>
{render_wg_bubbles(wg_distribution, linked=True)}
</div>
</section>
"""
    return page_shell("Overview", "index.html", body)


# ---------------------------------------------------------------------------
# Page: For Reviewers
# ---------------------------------------------------------------------------

def render_second_review_panel(conn):
    rows = fetch_flagged_claims(conn)
    if not rows:
        return (
            '<div class="alert-panel clear"><div class="alert-head">'
            '<span class="alert-badge">0</span><span class="alert-title">Awaiting second review</span></div>'
            '<p class="subtitle" style="margin:0">Nothing currently waiting on a second, independent reviewer.</p></div>'
        )
    items = []
    for issue_number, claim_label, verdict, reviewer, url in rows:
        items.append(
            f'<a class="alert-item" href="{esc(url)}"><span class="issue">#{issue_number}</span>'
            f"<span>{esc(claim_label)}: first read was <b>{esc(verdict)}</b> (by {esc(reviewer or 'unknown')}) "
            f"&mdash; needs an independent second read before it can close</span></a>"
        )
    return (
        f'<div class="alert-panel"><div class="alert-head">'
        f'<span class="alert-badge">{len(rows)}</span><span class="alert-title">Awaiting second review</span></div>'
        f'<div class="alert-list">{"".join(items)}</div></div>'
    )


def render_automatic_evaluation_panel(conn):
    rows = fetch_triage_signal(conn)
    cls = "clear" if not rows else "neutral"
    if not rows:
        body = '<p class="subtitle" style="margin:0">None of the unreviewed submissions trip this signal right now.</p>'
    else:
        items = "".join(
            f'<a class="alert-item" href="{esc(url)}"><span class="issue">#{n}</span><span>{esc(t)}</span></a>'
            for n, t, url in rows
        )
        body = f'<div class="alert-list">{items}</div>'
    return (
        f'<div class="alert-panel {cls}"><div class="alert-head">'
        f'<span class="alert-badge">{len(rows)}</span><span class="alert-title">Automatic evaluation: worth a closer look</span></div>'
        f'<p class="subtitle">The only thing a machine decides here: the submitter ticked no taxonomy role '
        f'(Section 3) and no theme (Section 4) on their own form. That is never a verdict, and it never blocks '
        f'review -- it is a free, deterministic flag that this one may need a closer read than usual.</p>'
        f'{body}</div>'
    )


def build_reviewers(conn):
    links = doc_links()
    all_use_cases = fetch_use_cases(conn)
    scope_rollups = fetch_scope_rollups(conn)
    pending_second_look = {issue for issue, _label, _verdict, _reviewer, _url in fetch_flagged_claims(conn)}

    new_rows = [row[:3] for row in all_use_cases if row[3] == "new"]
    rereview_rows = [
        row[:3] for row in all_use_cases
        if row[3] != "new" and row[0] not in scope_rollups and row[0] not in pending_second_look
    ]

    rereview_panel = (
        '<div class="alert-panel clear"><div class="alert-head">'
        '<span class="alert-badge">0</span><span class="alert-title">Needs re-review</span></div>'
        '<p class="subtitle" style="margin:0">Nothing currently sitting in a reconsider-this state.</p></div>'
    ) if not rereview_rows else (
        f'<div class="alert-panel neutral"><div class="alert-head">'
        f'<span class="alert-badge">{len(rereview_rows)}</span><span class="alert-title">Needs re-review</span></div>'
        f'<p class="subtitle">Previously reviewed, then explicitly reverted to unscored -- a reviewer decided '
        f'the earlier read did not hold up. Distinct from brand-new: these have history worth reading first.</p>'
        f'{render_chip_list(rereview_rows)}</div>'
    )

    new_panel = (
        '<div class="alert-panel clear"><div class="alert-head">'
        '<span class="alert-badge">0</span><span class="alert-title">New submissions</span></div>'
        '<p class="subtitle" style="margin:0">No brand-new, never-touched submissions right now.</p></div>'
    ) if not new_rows else (
        f'<div class="alert-panel new"><div class="alert-head">'
        f'<span class="alert-badge">{len(new_rows)}</span><span class="alert-title">New submissions</span></div>'
        f'<p class="subtitle">Never looked at. First read starts here.</p>'
        f'{render_chip_list(new_rows)}</div>'
    )

    body = f"""
<h1>For Reviewers</h1>
<p class="subtitle">New to reviewing? Start with
<a href="{esc(links['getting_started_url'])}">Getting Started as a Reviewer</a> --
plain-language steps and the exact commands. Full technical criteria is in
<a href="{esc(links['reviewer_workflow_url'])}">reviewer-workflow.md</a>.</p>

<section>
<h2>Awaiting second review</h2>
<p class="subtitle">A claim can't close as out of scope / not yet actionable until a second, independent reviewer has weighed in -- this is the actual queue to pick up.</p>
{render_second_review_panel(conn)}
</section>

<section>
<h2>New submissions ({len(new_rows)})</h2>
{new_panel}
</section>

<section>
<h2>Needs re-review ({len(rereview_rows)})</h2>
{rereview_panel}
</section>

<section>
<h2>Automatic evaluation</h2>
{render_automatic_evaluation_panel(conn)}
</section>
"""
    return page_shell("For Reviewers", "reviewers.html", body)


# ---------------------------------------------------------------------------
# Pages: By Working Group (a hub + one real page per WG)
# ---------------------------------------------------------------------------

def render_wg_subnav(wg_distribution, active_slug):
    links = "".join(
        f'<a class="{"active" if slug == active_slug else ""}" href="working-group-{esc(slug)}.html">{esc(name)}</a>'
        for slug, name, _p, _s in wg_distribution
    )
    hub_class = "active" if active_slug is None else ""
    return f'<div class="subnav"><a class="{hub_class}" href="working-groups.html">All Working Groups</a>{links}</div>'


def build_working_groups(conn):
    wg_distribution = fetch_wg_distribution(conn)

    body = f"""
<h1>By Working Group</h1>
{render_wg_subnav(wg_distribution, None)}
<p class="subtitle">Bubble size is total use cases tagged (primary + secondary). Click a bubble, or a tab above, to open that Working Group's own page.</p>
<div class="panel">{render_wg_bubbles(wg_distribution, linked=True)}</div>
"""
    return "working-groups.html", page_shell("By Working Group", "working-groups.html", body)


def build_working_group_pages(conn):
    """One real page per chartered Working Group, not a combined list --
    a WG lead should land on only their own backlog, with tabs to switch
    to another WG rather than scrolling past everyone else's."""
    wg_distribution = fetch_wg_distribution(conn)
    by_wg = fetch_grouped(conn, "working_groups", "slug", "working_group_id", "use_case_working_group_links", "use_case_id")

    pages = {}
    for slug, name, primary, secondary in wg_distribution:
        rows = by_wg.get(slug, [])
        body = f"""
<h1>{esc(name)}</h1>
{render_wg_subnav(wg_distribution, slug)}
<p class="subtitle">{primary} primary &middot; {secondary} secondary &middot; {len(rows)} use case(s) total.</p>
<div class="panel">{render_chip_list(rows)}</div>
"""
        pages[f"working-group-{slug}.html"] = page_shell(name, "working-groups.html", body)
    return pages


# ---------------------------------------------------------------------------
# Page: Browse
# ---------------------------------------------------------------------------

def build_browse(conn):
    by_theme = fetch_grouped(conn, "themes", "name", "theme_id", "use_case_theme_links", "use_case_id")
    unmapped = fetch_unmapped(conn)
    candidate_terms = fetch_candidate_taxonomy_terms(conn)
    candidate_terms_table = "".join(
        f"<tr><td>{esc(term)}</td><td>{esc(definition)}</td></tr>" for term, definition in candidate_terms
    ) or '<tr><td colspan="2" class="empty">None.</td></tr>'
    term_frequency = fetch_term_frequency(conn)

    body = f"""
<h1>Browse</h1>
<p class="subtitle">Slice the register by theme, find what still needs a theme or Working Group, or look up a candidate taxonomy term.</p>

<section>
<h2>Recurring terminology</h2>
<p class="subtitle">Word frequency across submitters' own narrative answers (not reviewer notes) -- no model, just
counting, each word counted once per submission so one long issue can't dominate. Bigger = said independently by
more submitters. Click a word to jump to a use case that uses it. This is a live candidate list for WG0's
terminology workstream (the TTR/TSG), not a finished glossary -- compare against
<a href="https://terms.sfractal.com" target="_blank" rel="noopener">terms.sfractal.com</a>, WG0's own terminology site.</p>
<div class="panel">{render_wordcloud(term_frequency)}</div>
</section>

<section>
<h2>By theme</h2>
<p class="subtitle">Grouped by the theme each submitter ticked as primary on their own form (Section 4) -- not a reviewer judgment.</p>
{render_grouped(by_theme)}
</section>

<section>
<h2>Unmapped (no theme or working group yet)</h2>
<p class="subtitle">Reviewed or not, these don't have a theme or a Working Group recorded yet.</p>
{render_chip_list(unmapped)}
</section>

<section>
<h2>Candidate taxonomy terms</h2>
<table><tr><th>Term</th><th>Definition</th></tr>{candidate_terms_table}</table>
</section>

<section>
<h2>Possible duplicates and overlaps</h2>
<p class="subtitle">Two different ways two use cases can turn out to be the same underlying problem: a reviewer said so directly, or they independently cite the same prior art or taxonomy term.</p>
{render_related(conn)}
</section>
"""
    return page_shell("Browse", "browse.html", body)


# ---------------------------------------------------------------------------
# Page: All Use Cases
# ---------------------------------------------------------------------------

def build_all_use_cases(conn):
    all_use_cases = fetch_use_cases(conn)
    scope_rollups = fetch_scope_rollups(conn)

    body = f"""
<h1>All Use Cases</h1>
<p class="subtitle">The full register, unfiltered.</p>
{render_full_table(all_use_cases, scope_rollups)}
"""
    return page_shell("All Use Cases", "all-use-cases.html", body)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="output HTML path (its directory holds every page)")
    args = parser.parse_args()

    conn = sqlite3.connect(db_path())

    out_dir = Path(args.out).parent
    out_dir.mkdir(parents=True, exist_ok=True)

    wg_hub_name, wg_hub_html = build_working_groups(conn)
    pages = {
        "index.html": build_overview(conn),
        "reviewers.html": build_reviewers(conn),
        wg_hub_name: wg_hub_html,
        "browse.html": build_browse(conn),
        "all-use-cases.html": build_all_use_cases(conn),
        **build_working_group_pages(conn),
    }
    for name, content in pages.items():
        (out_dir / name).write_text(content)
        print(f"wrote {out_dir / name}")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
