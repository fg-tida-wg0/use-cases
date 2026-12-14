# Reviewer Workflow

Only a small reviewer/curator group does this — not every submitter, and not
every field needs to be filled in.

## Statuses

```
new           -> just synced from GitHub, untouched
needs_review  -> a reviewer has looked but not finished mapping
mapped        -> theme/WG/taxonomy links are set
wg_input      -> handed to a working group as input
parked        -> valid but not actionable right now
closed        -> done, or the underlying GitHub issue was closed as invalid
```

Set with `review_use_case.py --issue N --status <status>`.

## What to check, in order

For each use case in the queue (`review_use_case.py --list-unreviewed`):

1. Is it valid and relevant to FG-TIDA's scope? (see "Checking scope and
   relevance" below)
2. Which theme or working group does it support?
   `--add-theme "Delegation"` / `--add-wg wg1-ra-aai`
3. What standards gap does it reveal, if any?
   `--add-standards-gap "..."`
4. Does it introduce or reinforce a taxonomy term?
   `--add-taxonomy-term "mandate"`
5. Is it related to an existing use case?
   `--related-to <other issue number>`

Don't feel obliged to fill in every field — map what's clear, leave the rest
for a later pass or another reviewer.

## Checking scope and relevance

Intake stays fully open — every submission is accepted, and nobody is turned
away before a reviewer looks at it. Scope is checked at review, not at the
door, and it's checked **per claim inside a submission, not per whole use
case** — a single submission can mix an in-scope claim with an out-of-scope
one. (Use case #72 is the worked example: its mandate-verification claim —
does this agent hold an authorized mandate for this use — is in scope; its
rights-compliance claim — did the use respect declared licensing terms — is
not, even though both sit in the same issue.)

Apply these in order:

1. **Structural-mechanism test (primary).** Does the claim's core mechanism
   involve establishing *who* is acting, *whether* they're authorized, or
   *whether* a claim about them can be independently checked? Look for an
   Attester/Verifier/Relying-Party shape, or a grantor/grantee/scope/validity
   delegation shape, sitting at the center of the claim — not incidental to
   it.
   - Present and central → in scope, continue to step 2 above.
   - Absent → go to the mechanism-gap test before concluding anything.

2. **Mechanism-gap test (corroboration).** Can you actually name an existing
   mechanism — not infer one from a citation list — that already fully
   covers the non-agent version of this problem? If yes, that corroborates
   "out of scope." If you can't point to one, don't reject on the structural
   test alone; flag it for a second reviewer instead.

3. **Substitution test (tiebreaker only).** Only if the two above disagree or
   neither gives a confident read: would the problem survive, unchanged, if
   the AI agent were replaced by a human or an ordinary system acting under
   the same authority? This is the weakest of the three — it depends on
   imagining a counterfactual, which different reviewers can read
   differently — so use it sparingly and don't rely on it alone.

**Before marking anything out of scope**, get a second reviewer's
independent read, or give the submitter a chance to respond — none of the
three tests above is reliable enough on its own to close a claim out
unilaterally. Record the reasoning either way (`--add-standards-gap`, or a
comment on the issue) so a rejected claim gets a specific, written answer
instead of silence.

Taxonomy/theme fit (step 2 in "What to check, in order") is a useful
secondary signal but never a standalone reason to accept — a submission can
be worded to fit an existing theme label without the underlying claim
actually belonging there. It's only reliable as a *reject* signal: a claim
that doesn't fit any existing theme or taxonomy term without stretching is
worth a second look, not an automatic pass.

## Commands

```bash
# queues
python scripts/review_use_case.py --list-unreviewed
python scripts/review_use_case.py --list-unmapped

# full pass on one issue
python scripts/review_use_case.py --issue 12 \
    --status mapped \
    --summary "Cross-border delegation of a payment mandate" \
    --reviewer alice \
    --add-theme Delegation --add-theme "Discovery and Cross-Border Trust" \
    --add-wg wg1-cdra:primary --add-wg wg2-ibea:secondary \
    --add-taxonomy-term mandate \
    --add-standards-gap "No standard for cross-border mandate revocation propagation" \
    --related-to 7
```

`--add-theme` and `--add-taxonomy-term` create the row if it doesn't already
exist — new themes/terms are expected to emerge from real use cases.
`--add-wg` requires the working group to already exist in `working_groups`
(add it to `curation/reference-data.yaml` when FG-TIDA forms a new one, then
run `scripts/load_reference_data.py`).

#### Primary vs. secondary

`--add-wg` takes an optional `:primary` or `:secondary` suffix (e.g.
`wg1-cdra:primary`). This generalizes to any number of Working Groups —
nothing about it is specific to WG1 or WG2, so a future WG3/WG4 needs no
code changes, just an entry in `curation/reference-data.yaml`.

- **At most one WG can be primary per use case.** The CLI refuses a second
  primary in the same command, and refuses adding a new primary while a
  different one is already recorded — demote the existing one explicitly
  first (`--add-wg <existing-slug>:secondary`).
- Omitting the role (`--add-wg wg1-cdra`, no suffix) never erases a role
  set earlier — only an explicit `:primary`/`:secondary` ever changes one.
- If a use case is tagged first with no role and given one later, the
  GitHub label is kept in sync either way (the earlier, unsuffixed label
  is removed and replaced) — this isn't limited to the moment of first
  tagging.

### Notifying the tagged Working Group

Tagging a use case to a WG with `--add-wg` only changes WG0's own data unless
the WG actually finds out — a label buried in a committed YAML file isn't
visible to anyone who isn't already looking for it. So the first time a
use case is linked to a given WG (never on a re-run of the same command),
the CLI:

1. **Automatically** adds that WG's GitHub label (e.g. `wg1-cdra`) to the
   issue itself, so it's a plain, bookmarkable GitHub search for anyone —
   `is:issue label:wg1-cdra` in `fg-tida-wg0/use-cases`. Pure
   categorization, not a public statement, so this step needs no review.
2. **Prints a draft** of a notification comment that @-mentions that WG's
   recorded `github_contact` (from `curation/reference-data.yaml`) — but
   does **not** post it. @-mentioning someone is a public statement
   attributed to the reviewer's account, so it must be read and approved
   by a human before it goes anywhere. The exact `gh issue comment` command
   to run is printed alongside the draft; posting it is a separate,
   deliberate action you take after reviewing the wording.

Both depend on `github_label`/`github_contact` being set for that WG in
`curation/reference-data.yaml`; a WG with neither set gets a warning printed
instead of a silent no-op.

## After running the CLI

Each update also rewrites `curation/mappings.yaml` — that file, not the
local sqlite db, is what other reviewers and the dashboard's daily rebuild
actually see. Commit and push it (or open a small PR) after a review pass:

```bash
git add curation/mappings.yaml
git commit -m "Review issue #12"
git push
```

The dashboard (`docs/dashboard.md`) picks up committed changes on its next
scheduled or manually triggered run.
