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
   `--add-theme "Delegation"` / `--add-wg wg1-cdra:primary`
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

Each claim settles into one of **three outcomes**, not two:

- **In scope** — tag and route it (step 2 below).
- **Out of scope** — the claim doesn't depend on anything about an
  autonomous agent; an existing, non-agent mechanism already handles it.
- **Not yet actionable** — a genuine trust/identity/agentic-AI mechanism,
  but no *currently chartered* Working Group covers it. This is explicitly
  **not** the same as out of scope — it's the register doing its actual
  job, surfacing a possible gap in the WG structure itself (see FG-TIDA's
  own charter, Section 2: the register exists so FG-TIDA sees the full
  range of situations, "not only the ones already on its radar").

Apply these in order:

1. **Structural-mechanism test (primary).** Does the claim's core mechanism
   involve, on *either* axis:
   - **Identity/authority** — establishing *who* is acting, *whether*
     they're authorized, or *whether* a claim about them can be
     independently checked (Attester/Verifier/Relying-Party, or
     grantor/grantee/scope/validity delegation shape); **or**
   - **Behaviour/enforcement** — verifying or constraining an agent's
     *generated* output against policy, where the check is needed only
     because the agent is non-deterministic/generative, not because of
     anything about its identity. Test this half with its own
     substitution: would a deterministic, rule-based system with the same
     authority have this failure mode at all? If only a generative agent
     can produce it (hallucinating a policy, improvising outside its
     brief), that's genuinely agent-specific even with no identity
     question in sight.

   Either axis passing is enough.
   - Present and central (either axis) → continue to the WG-fit test.
   - Absent on both axes → go to the mechanism-gap test before concluding
     anything.

2. **WG-fit test.** Does the claim's mechanism match the actual, *currently
   chartered* scope of a real FG-TIDA Working Group — checked against the
   real roster (`curation/reference-data.yaml`), not a fixed list of
   mechanism-shapes someone wrote down once. This doesn't replace step 1's
   reasoning, it's what that reasoning gets checked against: step 1 asks
   "is there a genuine mechanism here," step 2 asks "does FG-TIDA currently
   organize around that mechanism."
   - Matches a chartered WG → **in scope**, route there (this is usually
     also the answer to "which WG," step 2 in "What to check, in order").
   - Step 1 found a genuine mechanism, but it matches no current WG →
     **not yet actionable**, flagged rather than rejected.

3. **Mechanism-gap test (corroboration, only reached if step 1 found
   nothing on either axis).** Start from the submission itself — the issue
   template's **Section 7, "Duplication check,"** already asks the
   submitter to name existing standards or SDOs that touch the case and
   explain why that work doesn't already solve it (required under ITU-T
   Recommendation A.7 clause 7). Read that before doing your own search:
   does the submitter's own answer already cover the non-agent version of
   this problem? If it does, or if you can independently name a mechanism
   it missed, that corroborates "out of scope." If Section 7 is blank, or
   names something that doesn't actually close the gap, don't reject on
   step 1 alone; flag it for a second reviewer instead.

4. **Substitution test (tiebreaker only).** Only if the above disagree or
   none gives a confident read: would the problem survive, unchanged, if
   the AI agent were replaced by a human or an ordinary system acting under
   the same authority? This is the weakest of the four — it depends on
   imagining a counterfactual, which different reviewers can read
   differently — so use it sparingly and don't rely on it alone.

**Accepting a claim as "in" needs only one reviewer.** But **a claim can't
close as "out" or "not yet actionable" on one reviewer's read alone** — a
second, independent reviewer has to also record a verdict (`--second-claim-verdict`,
see "Commands" below) before it's settled, or the submitter gets a chance
to respond. This isn't bureaucratic caution: even a careful, considered
read of these tests can be wrong (two use cases reviewed for this register
were misjudged on a first pass and only caught because a second person
pushed back). Record the reasoning either way
(`--claim-reasoning`/`--second-claim-reasoning`) so a rejected claim gets a
specific, written answer instead of silence. `--list-flagged` shows every
claim currently waiting on that second look.

Taxonomy/theme fit (step 2 in "What to check, in order") is a useful
secondary signal but never a standalone reason to accept — a submission can
be worded to fit an existing theme label without the underlying claim
actually belonging there. It's only reliable as a *reject* signal: a claim
that doesn't fit any existing theme or taxonomy term without stretching is
worth a second look, not an automatic pass.

### Blind-then-reveal, once the automatic classifier is running

`classify_scope.py` (see "Commands" below) scores each claim automatically
— its own guess, confidence, and matched WG — but writes those fields
without ever showing them to a reviewer. Record your own
`--claim-verdict` first; only after that's saved can `--reveal-claim` show
the classifier's guess alongside it. This order matters: if the machine's
guess were visible before a reviewer forms their own view, the "second
look" requirement above quietly collapses into rubber-stamping the first
(automated) read instead of an actual independent one. A disagreement
between a reviewer's blind read and the classifier's guess is itself a
useful signal, but it's never the thing that settles a claim — the
reviewer's and second reviewer's verdicts are.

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

# per-claim scope review
python scripts/review_use_case.py --issue 72 --claim "mandate check" \
    --claim-summary "Does this agent hold an authorized mandate for this use" \
    --claim-verdict in --claim-test structural-mechanism \
    --claim-reasoning "Grantor/grantee/scope shape, central to the claim" \
    --reviewer alice

# the required second look, once the first is already saved
python scripts/review_use_case.py --issue 13 --claim "hallucinated refund enforcement" \
    --second-claim-verdict in --second-reviewer bob \
    --second-claim-reasoning "Deterministic system can't hallucinate a policy -- agent-specific"

python scripts/review_use_case.py --issue 72 --claim "mandate check" --reveal-claim
python scripts/review_use_case.py --list-flagged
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
