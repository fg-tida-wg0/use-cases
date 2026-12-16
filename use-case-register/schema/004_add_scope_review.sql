-- Per-claim scope review: a use case can contain more than one claim, and
-- each claim is judged independently (see docs/reviewer-workflow.md,
-- "Checking scope and relevance"). Previously there was nowhere structured
-- to record this -- review_notes is one freeform field per whole issue.
-- Same shape of gap migration 003 fixed for primary/secondary WG roles.

CREATE TABLE IF NOT EXISTS use_case_claims (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    use_case_id     INTEGER NOT NULL REFERENCES use_cases(id),
    claim_label     TEXT NOT NULL,   -- short reviewer-given label, e.g. "mandate check"
    claim_summary   TEXT,            -- one sentence on what this claim actually asserts

    -- The reviewer's own independent read, recorded BEFORE the classifier's
    -- guess is revealed (see "Blind-then-reveal" in reviewer-workflow.md).
    reviewer_verdict    TEXT CHECK (reviewer_verdict IN ('in', 'out', 'not_yet_actionable') OR reviewer_verdict IS NULL),
    reviewer_reasoning  TEXT,
    reviewer            TEXT,
    reviewed_at          TEXT,

    -- A second, independent reviewer -- required before a claim is closed
    -- as 'out' or 'not_yet_actionable' (never required to accept 'in').
    second_reviewer_verdict   TEXT CHECK (second_reviewer_verdict IN ('in', 'out', 'not_yet_actionable') OR second_reviewer_verdict IS NULL),
    second_reviewer_reasoning TEXT,
    second_reviewer            TEXT,
    second_reviewed_at          TEXT,

    -- The automatic classifier's guess (classify_scope.py). Written
    -- whenever the classifier runs; never read by a reviewer until that
    -- reviewer's own `reviewer_verdict` is already saved for this claim.
    auto_verdict        TEXT CHECK (auto_verdict IN ('in', 'out', 'not_yet_actionable') OR auto_verdict IS NULL),
    auto_confidence     REAL,   -- 0.0 (total doubt) to 1.0 (very confident)
    auto_rationale      TEXT,
    auto_matched_wg     TEXT,   -- working_groups.slug this claim's mechanism matches, if any
    auto_classified_at  TEXT,

    -- Which test actually settled it, for anyone auditing a decision later.
    settled_by_test TEXT CHECK (settled_by_test IN
        ('structural-mechanism', 'wg-fit', 'mechanism-gap', 'substitution') OR settled_by_test IS NULL)
);

CREATE INDEX IF NOT EXISTS idx_use_case_claims_use_case ON use_case_claims(use_case_id);

-- A use case's overall scope rollup (for the dashboard's KPI counts) is
-- derived from its claims, not stored redundantly: 'in' if every claim is
-- 'in', 'out' if every claim is 'out', 'mixed' if claims disagree, and
-- 'not_yet_actionable' if every non-'in' claim is specifically that. See
-- scripts/_curation.py for the rollup query, not a column here -- a cached
-- column would drift the moment a claim's verdict changes.
