# Getting Started as a Reviewer

A plain-language companion to `reviewer-workflow.md` (the full technical
reference) and `scope-criteria.md`\* (the full test logic). Read this first
if you're new; go to those two when you need the exact rules.

\* published separately as a shareable page — ask a co-chair for the link if
you don't have it.

## What the register is

Every submitted use case is a GitHub issue. A small reviewer group looks at
each one, decides whether it actually belongs to FG-TIDA, and — if it does
— tags it with a theme and a Working Group so the right people see it. The
dashboard is the public, read-only view of all of that.

## What the dashboard shows, section by section

- **The number cards at the top** — how many use cases exist in total, how
  many have actually been reviewed, and of those, how many are in scope,
  out of scope, or mixed (part in, part out — see below).
- **"How a submission gets reviewed"** — the five-step pipeline, so anyone
  can see how a scope decision gets made, not just the result.
- **"Scope at a glance"** — a bar breakdown of the reviewed use cases, plus
  a legend spelling out exactly what every label on the page means (both
  the scope labels — in / out / mixed / not yet actionable — and the
  status labels — new / needs_review / mapped / wg_input / parked /
  closed).
- **"Awaiting a second reviewer"** — this is the actual reviewer queue. A
  claim lands here when a first reviewer called it out of scope or not yet
  actionable, and it stays here until a second, independent reviewer looks
  at it too. **This is where to start if you're picking up review work.**
- **"All use cases"** — every submission, with its current status and
  scope.

## The core rule, in one sentence

**Check scope per claim, not per whole submission** — one use case can
contain an in-scope question and an out-of-scope question side by side
(use case #72 is the standing example: a mandate question is in scope, a
licensing-compliance question in the same issue is not).

## How to actually review one

1. **Pick a use case.** Either a fresh one (`--list-unreviewed`) or one
   waiting on your second look (`--list-flagged`).
2. **Read it fully**, and decide: is this one claim, or does it bundle more
   than one question together? Give each a short label.
3. **For each claim, ask:**
   - Does it hinge on *who* is acting, *whether* they're authorized, or a
     *behaviour/enforcement* check that only makes sense because the agent
     is generative (could a deterministic script fail this same way)?
   - If yes — does it match a real, currently chartered Working Group's
     scope? (Check the roster, don't guess from memory.)
   - If you genuinely can't find a mechanism at all, check the
     submission's own **Section 7 (Duplication check)** first — the
     submitter was already asked to name existing standards and explain
     the gap. Does their answer already cover the non-agent version? If
     not, can *you* name something that does?
4. **Record your own read before looking at anything else** — don't peek
   at a classifier guess first if one exists for this claim.
5. **If your read is "in,"** you're done — tag the theme/Working Group and
   move on.
6. **If your read is "out" or "not yet actionable,"** it isn't settled yet.
   It needs a second reviewer's independent read before it closes. That's
   not extra bureaucracy — it's caught real mistakes before (see
   `reviewer-workflow.md`'s own history).

## Commands you'll actually use

```bash
# find something to work on
python scripts/review_use_case.py --list-unreviewed
python scripts/review_use_case.py --list-flagged

# record your own read of one claim
python scripts/review_use_case.py --issue 72 --claim "mandate check" \
    --claim-summary "one sentence on what this claim actually asserts" \
    --claim-verdict in --claim-test structural-mechanism \
    --claim-reasoning "why you called it this way" \
    --reviewer <your name>

# giving the required second look on someone else's flagged claim
python scripts/review_use_case.py --issue 13 --claim "<the same label they used>" \
    --second-claim-verdict out --second-reviewer <your name> \
    --second-claim-reasoning "why you agree or disagree"

# once your own verdict is saved, you can see what the classifier guessed
python scripts/review_use_case.py --issue 72 --claim "mandate check" --reveal-claim

# tag the theme/working group once a claim is settled in-scope
python scripts/review_use_case.py --issue 72 --status mapped \
    --add-theme Delegation --add-wg wg2-ibea:primary
```

`--claim-test` is one of `structural-mechanism`, `wg-fit`, `mechanism-gap`,
`substitution` — whichever test actually settled your read; see
`reviewer-workflow.md` if you're unsure which applies.

## When you're not sure

Flag it and move on — don't sit on one case trying to force a confident
answer. `--claim-reasoning` is there specifically so your uncertainty is
visible to whoever reviews it next, instead of disappearing.
