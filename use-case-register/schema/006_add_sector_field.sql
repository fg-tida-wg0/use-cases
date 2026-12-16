-- Section 1, "Sector" checkboxes -- which industries a submission ticks
-- (a cross-industry case may tick several). Same deterministic-extraction
-- pattern as the taxonomy-role and theme fields already in
-- use_case_submission_fields (005); feeds the dashboard's sector
-- distribution view, nothing else.

ALTER TABLE use_case_submission_fields ADD COLUMN sectors_ticked TEXT;
