#!/usr/bin/env python3
"""Deterministic extraction of the issue template's own structured fields.

No model, no API key, no network call beyond what sync_github_issues.py
already did, no judgment call -- just parsing checkboxes and a table the
submitter already filled in. Re-running this is always safe: it only
overwrites use_case_submission_fields, never anything a reviewer owns.

This produces a TRIAGE SIGNAL, not a verdict. In particular: a submission
with no taxonomy role ticked and no theme ticked is worth a reviewer's
attention, but it is never auto-flagged as out of scope by this script --
see docs/reviewer-workflow.md for why a mechanical signal like this is
only ever a prompt to look closer, never a substitute for judgment.

Usage:
  python scripts/extract_submission_fields.py              # all use cases
  python scripts/extract_submission_fields.py --issue 72    # just one
"""

import argparse
import re
import sqlite3
import sys

from _env import db_path

TAXONOMY_ROLES = [
    "Principal", "Relying party", "Builder", "Deployer / Owner",
    "Agent instance", "User", "Infra provider", "Attestor", "Other",
]
SECTORS = [
    "Education", "Displaced persons / humanitarian", "Health",
    "Financial services", "Telecom", "Media and publishing", "Logistics",
    "Energy", "Critical infrastructure", "Smart home / IoT", "Other",
]
MATURITY_STATES = ["Hypothetical", "Pilot in progress", "Deployed in production"]
CONFIDENTIALITY_LEVELS = ["Public", "FG-internal only", "Redact before publication"]

# A ticked box in the wild: [x], [X], [x ], [ x] (stray space either side,
# seen in several real submissions), or the occasional "\(x\)" LaTeX-ish
# escaping. An empty box is [ ], [], or similar with nothing between.
TICK = r"\[\s*(?:x|X)\s*\]|\\?\(\s*x\s*\\?\)"


def is_ticked(line):
    return re.search(TICK, line) is not None


def extract_checkbox_list(body, candidates):
    """Returns the subset of `candidates` whose list item, anywhere in the
    body, is ticked. Order-independent and section-independent on purpose
    -- real submissions don't always nest these under the exact heading
    the template puts them under."""
    ticked = []
    for label in candidates:
        # the label may be followed by punctuation, an em-dash explanation,
        # or nothing; match the checkbox and the label on the same line.
        pattern = rf"-\s*(?:{TICK})\s*{re.escape(label)}\b"
        if re.search(pattern, body):
            ticked.append(label)
    return ticked


def extract_theme_table(body):
    """Section 4's table: | Theme | Yes | Primary | Justification |.
    Returns (themes_ticked: list[str], primary_theme: str|None)."""
    themes_ticked = []
    primary = None
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        theme_name = cells[0]
        if theme_name in ("Theme", "---", "") or set(theme_name) <= {"-", " "}:
            continue
        yes_cell, primary_cell = cells[1], cells[2]
        if is_ticked(yes_cell):
            themes_ticked.append(theme_name)
            if is_ticked(primary_cell):
                primary = theme_name
    return themes_ticked, primary


def extract_labeled_field(body, label):
    """Pulls the text after a bold field label, e.g. '**Overlap notes**
    *(...)*:' up to the next bold field label or the next heading. Returns
    None if the label isn't found, "" if found but left blank."""
    pattern = rf"\*\*{re.escape(label)}\*\*[^:]*:\s*(.*?)(?=\n\*\*|\n##|\Z)"
    m = re.search(pattern, body, re.DOTALL)
    if not m:
        return None
    return m.group(1).strip()


def extract_one(body):
    taxonomy_roles = extract_checkbox_list(body, TAXONOMY_ROLES)
    sectors = extract_checkbox_list(body, SECTORS)
    themes_ticked, theme_primary = extract_theme_table(body)
    maturity = extract_checkbox_list(body, MATURITY_STATES)
    confidentiality = extract_checkbox_list(body, CONFIDENTIALITY_LEVELS)
    return {
        "taxonomy_roles_ticked": ", ".join(taxonomy_roles) or None,
        "sectors_ticked": ", ".join(sectors) or None,
        "themes_ticked": ", ".join(themes_ticked) or None,
        "theme_primary": theme_primary,
        "duplication_existing_standards": extract_labeled_field(body, "Existing standards or SDOs"),
        "duplication_overlap_notes": extract_labeled_field(body, "Overlap notes"),
        "maturity_status": maturity[0] if maturity else None,
        "confidentiality_level": confidentiality[0] if confidentiality else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=int, help="extract just this issue")
    args = parser.parse_args()

    conn = sqlite3.connect(db_path())
    if args.issue:
        rows = conn.execute(
            "SELECT id, github_issue_number, body FROM use_cases WHERE github_issue_number = ?",
            (args.issue,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT id, github_issue_number, body FROM use_cases ORDER BY github_issue_number").fetchall()

    if not rows:
        print("nothing to extract")
        return 0

    no_role_no_theme = []
    for use_case_id, issue_number, body in rows:
        fields = extract_one(body or "")
        conn.execute(
            """INSERT INTO use_case_submission_fields
               (use_case_id, taxonomy_roles_ticked, sectors_ticked, themes_ticked, theme_primary,
                duplication_existing_standards, duplication_overlap_notes,
                maturity_status, confidentiality_level, extracted_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
               ON CONFLICT(use_case_id) DO UPDATE SET
                 taxonomy_roles_ticked = excluded.taxonomy_roles_ticked,
                 sectors_ticked = excluded.sectors_ticked,
                 themes_ticked = excluded.themes_ticked,
                 theme_primary = excluded.theme_primary,
                 duplication_existing_standards = excluded.duplication_existing_standards,
                 duplication_overlap_notes = excluded.duplication_overlap_notes,
                 maturity_status = excluded.maturity_status,
                 confidentiality_level = excluded.confidentiality_level,
                 extracted_at = excluded.extracted_at""",
            (use_case_id, fields["taxonomy_roles_ticked"], fields["sectors_ticked"],
             fields["themes_ticked"], fields["theme_primary"],
             fields["duplication_existing_standards"], fields["duplication_overlap_notes"],
             fields["maturity_status"], fields["confidentiality_level"]),
        )
        if not fields["taxonomy_roles_ticked"] and not fields["themes_ticked"]:
            no_role_no_theme.append(issue_number)

    conn.commit()
    print(f"extracted fields for {len(rows)} use case(s)")
    if no_role_no_theme:
        print(f"triage signal -- no taxonomy role AND no theme ticked ({len(no_role_no_theme)}): {no_role_no_theme}")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
