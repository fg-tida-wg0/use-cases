-- Deterministic extraction of the issue template's own structured fields --
-- no model, no API, no judgment call. design.md flagged this as
-- deliberately deferred ("until there's enough real submission volume to
-- know which fields are worth automating") -- 59 real submissions is
-- enough to know now.
--
-- This is a TRIAGE SIGNAL, not a verdict: a submission ticking no
-- taxonomy role and no theme is worth a reviewer's attention, but it is
-- not auto-rejected. Nothing here writes review_status, review_notes, or
-- any use_case_claims column -- those stay entirely human-owned.

CREATE TABLE IF NOT EXISTS use_case_submission_fields (
    use_case_id            INTEGER PRIMARY KEY REFERENCES use_cases(id),

    -- Section 3, "Taxonomy roles involved" -- comma-joined list of the
    -- ticked boxes, verbatim as the template labels them (Principal,
    -- Relying party, Builder, Deployer / Owner, Agent instance, User,
    -- Infra provider, Attestor, Other).
    taxonomy_roles_ticked   TEXT,

    -- Section 4, "Theme relevance" table -- every theme with its "Yes"
    -- box ticked, and separately, whichever one (if any) has "Primary"
    -- ticked too. A submission with no theme ticked at all is a real
    -- triage signal, not an extraction failure.
    themes_ticked           TEXT,
    theme_primary            TEXT,

    -- Section 7, "Duplication check" -- the submitter's own prior-art
    -- answer, verbatim. Feeds the mechanism-gap test directly (see
    -- reviewer-workflow.md) instead of a reviewer re-deriving it blind.
    duplication_existing_standards TEXT,
    duplication_overlap_notes      TEXT,

    -- Section 8, "Maturity" -- Hypothetical / Pilot in progress /
    -- Deployed in production.
    maturity_status          TEXT,

    -- Section 9, confidentiality level -- Public / FG-internal only /
    -- Redact before publication. Already enforced elsewhere for
    -- publishing (dashboard.md); recorded here too so it travels with
    -- the rest of the extracted fields.
    confidentiality_level    TEXT,

    -- When no taxonomy role AND no theme were ticked at all: the
    -- single cheapest, most reliable triage signal this extraction
    -- produces. Computed, not asked for, so it can't drift out of sync
    -- with the two columns above.
    extracted_at              TEXT
);
