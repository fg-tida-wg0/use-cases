"""Shared helpers for reading/writing curated use-case state.

Used by review_use_case.py (writes curation/mappings.yaml as a side effect
of a reviewer's CLI update) and load_curation.py (reads it back to rebuild
the sqlite cache, e.g. in CI). Keeping the get-or-create/link logic here
means neither script re-implements it.
"""

from pathlib import Path

import yaml

REGISTER_ROOT = Path(__file__).resolve().parent.parent
MAPPINGS_PATH = REGISTER_ROOT / "curation" / "mappings.yaml"

CURATED_FIELDS = [
    "review_status", "summary", "review_notes", "priority",
    "reviewer", "reviewed_at",
]
LINK_FIELDS = [
    "themes", "working_groups", "working_group_roles", "taxonomy_terms",
    "standards_gaps", "related_use_cases",
]

SCOPE_VERDICTS = {"in", "out", "not_yet_actionable"}
SCOPE_TESTS = {"structural-mechanism", "wg-fit", "mechanism-gap", "substitution"}

CLAIM_FIELDS = [
    "claim_label", "claim_summary",
    "reviewer_verdict", "reviewer_reasoning", "reviewer", "reviewed_at",
    "second_reviewer_verdict", "second_reviewer_reasoning", "second_reviewer", "second_reviewed_at",
    "auto_verdict", "auto_confidence", "auto_rationale", "auto_matched_wg", "auto_classified_at",
    "settled_by_test",
]


def load_mappings():
    if not MAPPINGS_PATH.exists():
        return {}
    return yaml.safe_load(MAPPINGS_PATH.read_text()) or {}


def save_mappings(mappings):
    MAPPINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    MAPPINGS_PATH.write_text(
        yaml.safe_dump(mappings, sort_keys=True, allow_unicode=True)
    )


def get_or_create(conn, table, name_column, name):
    row = conn.execute(
        f"SELECT id FROM {table} WHERE {name_column} = ?", (name,)
    ).fetchone()
    if row:
        return row[0]
    cur = conn.execute(f"INSERT INTO {table} ({name_column}) VALUES (?)", (name,))
    return cur.lastrowid


def link(conn, link_table, use_case_col, other_col, use_case_id, other_id):
    conn.execute(
        f"""INSERT OR IGNORE INTO {link_table} ({use_case_col}, {other_col})
            VALUES (?, ?)""",
        (use_case_id, other_id),
    )


def get_use_case_id(conn, issue_number):
    row = conn.execute(
        "SELECT id FROM use_cases WHERE github_issue_number = ?", (issue_number,)
    ).fetchone()
    return row[0] if row else None


def apply_working_group_link(conn, use_case_id, wg_slug, role=None):
    """Links the use case to the named Working Group, with an optional
    role ('primary' / 'secondary' / None -- enforced by the schema's CHECK
    constraint, not re-validated here).

    Returns None if the slug is unknown (nothing linked). Otherwise returns
    a dict:
      is_new          -- False if this use case/WG pair was already linked
                         before this call (e.g. a reviewer re-running the
                         same command). Callers use this to avoid
                         re-drafting a GitHub notification for a WG
                         already notified once.
      previous_role   -- the role stored before this call (None if there
                         was none, or if is_new).
      role            -- the role stored AFTER this call -- passing
                         role=None never erases a role set earlier
                         (COALESCE on conflict), so this can differ from
                         the role argument actually passed in.
      github_label / github_contact -- as recorded on the WG itself.

    Callers should compare previous_role to role to decide whether a
    GitHub label needs updating, independently of is_new -- a role can
    change on a WG that was already linked (e.g. tagged with no role
    first, given one later).
    """
    row = conn.execute(
        "SELECT id, github_label, github_contact FROM working_groups WHERE slug = ?",
        (wg_slug,),
    ).fetchone()
    if row is None:
        return None
    wg_id, github_label, github_contact = row

    existing = conn.execute(
        """SELECT role FROM use_case_working_group_links
           WHERE use_case_id = ? AND working_group_id = ?""",
        (use_case_id, wg_id),
    ).fetchone()
    is_new = existing is None
    previous_role = existing[0] if existing else None

    # COALESCE on conflict: passing role=None never erases an existing
    # role (e.g. a reviewer re-running the same command without retyping
    # ':primary') -- only an explicit role value ever overwrites one.
    conn.execute(
        """INSERT INTO use_case_working_group_links (use_case_id, working_group_id, role)
           VALUES (?, ?, ?)
           ON CONFLICT (use_case_id, working_group_id)
           DO UPDATE SET role = COALESCE(excluded.role, use_case_working_group_links.role)""",
        (use_case_id, wg_id, role),
    )
    final_role = role if role is not None else previous_role
    return {
        "is_new": is_new,
        "previous_role": previous_role,
        "role": final_role,
        "github_label": github_label,
        "github_contact": github_contact,
    }


def get_primary_wg_slug(conn, use_case_id):
    """The slug of the use case's current primary WG, if any (at most one
    is ever expected -- enforced by the CLI, not the schema)."""
    row = conn.execute(
        """SELECT w.slug FROM use_case_working_group_links l
           JOIN working_groups w ON w.id = l.working_group_id
           WHERE l.use_case_id = ? AND l.role = 'primary'""",
        (use_case_id,),
    ).fetchone()
    return row[0] if row else None


def apply_theme_link(conn, use_case_id, theme_name):
    theme_id = get_or_create(conn, "themes", "name", theme_name)
    link(conn, "use_case_theme_links", "use_case_id", "theme_id", use_case_id, theme_id)


def apply_taxonomy_link(conn, use_case_id, term):
    term_id = get_or_create(conn, "taxonomy_terms", "term", term)
    link(conn, "use_case_taxonomy_links", "use_case_id", "taxonomy_term_id", use_case_id, term_id)


def apply_standards_gap_link(conn, use_case_id, title):
    gap_id = get_or_create(conn, "standards_gaps", "title", title)
    link(conn, "use_case_standards_gap_links", "use_case_id", "standards_gap_id", use_case_id, gap_id)


def apply_related_link(conn, use_case_id, other_issue_number):
    other_id = get_use_case_id(conn, other_issue_number)
    if other_id is None:
        return False
    a, b = sorted((use_case_id, other_id))
    conn.execute(
        "INSERT OR IGNORE INTO related_use_case_links (use_case_id_a, use_case_id_b) VALUES (?, ?)",
        (a, b),
    )
    return True


def get_or_create_claim(conn, use_case_id, claim_label):
    row = conn.execute(
        "SELECT id FROM use_case_claims WHERE use_case_id = ? AND claim_label = ?",
        (use_case_id, claim_label),
    ).fetchone()
    if row:
        return row[0]
    cur = conn.execute(
        "INSERT INTO use_case_claims (use_case_id, claim_label) VALUES (?, ?)",
        (use_case_id, claim_label),
    )
    return cur.lastrowid


def apply_claim_update(conn, use_case_id, claim_label, fields):
    """fields: a dict of column -> value, only CLAIM_FIELDS keys with a
    non-None value are written (same partial-update convention as
    apply_entry). Returns the claim's row id."""
    claim_id = get_or_create_claim(conn, use_case_id, claim_label)
    updates, params = [], []
    for field in CLAIM_FIELDS:
        value = fields.get(field)
        if value is not None:
            updates.append(f"{field} = ?")
            params.append(value)
    if updates:
        params.append(claim_id)
        conn.execute(f"UPDATE use_case_claims SET {', '.join(updates)} WHERE id = ?", params)
    return claim_id


def read_claims(conn, use_case_id):
    rows = conn.execute(
        f"""SELECT {', '.join(CLAIM_FIELDS)} FROM use_case_claims
            WHERE use_case_id = ? ORDER BY id""",
        (use_case_id,),
    ).fetchall()
    return [dict(zip(CLAIM_FIELDS, row)) for row in rows]


def claim_settled_verdict(claim):
    """The verdict that actually governs this claim, enforcing "no
    unilateral reject" (reviewer-workflow.md): accepting 'in' needs only
    the first reviewer, but 'out' or 'not_yet_actionable' isn't settled
    until a second, independent reviewer has also recorded a verdict --
    the second reviewer's read is what governs once it exists, since
    disagreement is exactly what routes a claim back for discussion rather
    than auto-resolving. Returns None for a claim that isn't settled yet
    (still awaiting that second look), which callers should treat as
    "pending," not as any particular verdict."""
    first = claim["reviewer_verdict"]
    if first == "in":
        return "in"
    if first in ("out", "not_yet_actionable"):
        return claim["second_reviewer_verdict"]  # None until a second reviewer weighs in
    return None


def rollup_scope(conn, use_case_id):
    """One of 'in', 'out', 'mixed', 'not_yet_actionable', or None (no
    claims recorded, or none settled yet) -- see schema/004, bottom
    comment, for the rule. A claim with no settled verdict at all is
    treated as not-yet-reviewed and excluded; a use case with at least one
    settled claim and at least one still-unsettled claim is still reported
    by its settled claims alone (the dashboard separately surfaces
    in-review counts, see docs/dashboard.md)."""
    claims = read_claims(conn, use_case_id)
    verdicts = {claim_settled_verdict(c) for c in claims}
    verdicts.discard(None)
    if not verdicts:
        return None
    if verdicts == {"in"}:
        return "in"
    if verdicts == {"out"}:
        return "out"
    if verdicts == {"not_yet_actionable"}:
        return "not_yet_actionable"
    return "mixed"


def claims_awaiting_second_look(conn):
    """(issue_number, claim_label, reviewer_verdict, reviewer, github_issue_url)
    for every claim whose first reviewer called 'out' or 'not_yet_actionable'
    but no second reviewer has weighed in yet -- the queue a second reviewer
    actually works from."""
    return conn.execute(
        """SELECT uc.github_issue_number, c.claim_label, c.reviewer_verdict, c.reviewer, uc.github_issue_url
           FROM use_case_claims c JOIN use_cases uc ON uc.id = c.use_case_id
           WHERE c.reviewer_verdict IN ('out', 'not_yet_actionable')
             AND c.second_reviewer_verdict IS NULL
           ORDER BY uc.github_issue_number"""
    ).fetchall()


def apply_entry(conn, issue_number, entry):
    """Apply one curation/mappings.yaml entry onto the use_cases row + link
    tables for that issue. Silently skips link targets that don't (yet)
    exist (e.g. a related_use_case not synced), same as a partial CLI run."""
    use_case_id = get_use_case_id(conn, issue_number)
    if use_case_id is None:
        return False

    updates, params = [], []
    for field in CURATED_FIELDS:
        value = entry.get(field)
        if value is not None:
            updates.append(f"{field} = ?")
            params.append(value)
    if updates:
        params.append(use_case_id)
        conn.execute(f"UPDATE use_cases SET {', '.join(updates)} WHERE id = ?", params)

    for theme in entry.get("themes") or []:
        apply_theme_link(conn, use_case_id, theme)
    roles = entry.get("working_group_roles") or {}
    for wg_slug in entry.get("working_groups") or []:
        apply_working_group_link(conn, use_case_id, wg_slug, role=roles.get(wg_slug))
    for term in entry.get("taxonomy_terms") or []:
        apply_taxonomy_link(conn, use_case_id, term)
    for gap in entry.get("standards_gaps") or []:
        apply_standards_gap_link(conn, use_case_id, gap)
    for other_issue in entry.get("related_use_cases") or []:
        apply_related_link(conn, use_case_id, other_issue)

    for claim_label, claim_fields in (entry.get("claims") or {}).items():
        apply_claim_update(conn, use_case_id, claim_label, claim_fields)

    return True
