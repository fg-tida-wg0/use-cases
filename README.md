# FG-TIDA Use Cases

This repository is WG0's use-case register for the ITU-T Focus Group on
Trust and Identity for Humans and Agentic AI (FG-TIDA).

## What FG-TIDA and WG0 are

**FG-TIDA** studies how trust and identity work when AI agents act
autonomously on behalf of people and organizations — making payments,
accessing records, crossing borders, moving code through a supply chain.
It's organized into several Working Groups, each covering one concern
(continuous attestation, identity and enforcement, discovery, and others).

**WG0** (this group) doesn't own any of those technical concerns itself.
Its job is the shared foundation every other Working Group depends on:
a curated register of real-world situations (this repository), one agreed
meaning per term, a taxonomy that lets two unrelated situations prove
they're actually the same underlying problem, and — eventually — formal
rules precise enough for a real system to check. Each depends on the one
before it, which is why this register comes first.

## What this register is for

People and organizations submit real (or carefully hypothetical)
situations as GitHub issues: who is acting, what they're trying to do,
what goes wrong today, and why. WG0 reviews each one, decides whether it
actually belongs to FG-TIDA, and — if it does — tags it with a theme and
routes it to the Working Group whose job it actually is.

**The review test, in one line:** a submission is only in scope if the
problem it describes actually needs an AI agent to exist — something that
wouldn't happen, or wouldn't happen the same way, if a human or an
ordinary computer program did the same job instead. An AI being present
somewhere in the story isn't enough on its own. A full plain-language
walkthrough of this, with worked real examples, is in
[`use-case-register/docs/getting-started-for-reviewers.md`](use-case-register/docs/getting-started-for-reviewers.md).

This matters because the register is explicitly not a one-way routing
table: a use case that doesn't fit any Working Group's *current* charter
isn't automatically rejected — it can mean FG-TIDA's own structure has a
gap worth knowing about. Scope review is where that gets decided
carefully, not guessed at.

## How a submission actually gets reviewed

1. **Submit** — any GitHub issue against the template. Nobody is turned
   away before review.
2. **Reviewer reads it, blind** — applies the scope test above, claim by
   claim (one submission can have more than one distinct question inside
   it), with no prior guess shown.
3. **A second, independent reviewer** has to agree before anything closes
   as out of scope or not-yet-actionable — never required just to accept
   something as in scope, but always required to reject it.
4. **In-scope claims get routed** to a theme and a Working Group.

The live dashboard (published from `use-case-register/`, rebuilt daily —
ask a co-chair for the link if GitHub Pages isn't enabled yet for this
repo) shows exactly where every submission stands against this process,
including what's currently waiting on that second reviewer.

## Submissions

The full, current list of submissions — with status, scope, and
working-group routing — is the live dashboard, not a hand-maintained table
here (an earlier version of this README kept one; it fell out of date and
its links pointed at the wrong GitHub org, so it's gone rather than fixed
in place). Browse [open use-case issues](https://github.com/fg-tida-wg0/use-cases/issues?q=is%3Aissue+label%3Ause-case)
directly if you don't have the dashboard link yet.

| 20 | Contextual trust under recursive human–agent escalation | International IT pre-standardization and collaborative software engineering | Individual expert contribution — Iván Abril Palma, The Integral Management Society / Tegrity.AI | Dynamic Identity | [#20](https://github.com/FG-TIDA/use-cases/issues/20) |
| 21 | When the controls work but the system fails — six failure scenarios and three implementation walkthroughs | Cross-sector | The Integral Management Society / Tegrity.AI | Runtime Enforcement (Control Plane) | [#21](https://github.com/FG-TIDA/use-cases/issues/21) |

## Contributing

- Create a [new issue](https://github.com/fg-tida-wg0/use-cases/issues/new/choose)
  and complete every required field.
- That's it — a submission doesn't need a corresponding edit anywhere else
  in this repo. A small reviewer group picks it up from there.

## Where to go next

| If you want to... | Read |
|---|---|
| Understand what WG0 is trying to do, in plain terms | this file |
| Actually review a submission | [`getting-started-for-reviewers.md`](use-case-register/docs/getting-started-for-reviewers.md) |
| See the exact technical scope criteria | [`reviewer-workflow.md`](use-case-register/docs/reviewer-workflow.md) |
| Understand the register's data model and design choices | [`design.md`](use-case-register/docs/design.md) |
| See what's been reviewed so far, and why | ask a co-chair for the Review Rundown |
