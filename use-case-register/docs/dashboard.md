# Dashboard

A read-only, no-login, no-terminal view of the register, published as a
static page via GitHub Pages. It shows the same views the CLI's queue
commands and CSV export cover, in a browser:

- Summary cards: total use cases, use cases reviewed, in scope / out of
  scope / mixed, working groups engaged, themes with support, standards
  gaps identified.
- A plain explanation of the review pipeline itself (submit → auto-classify
  → blind reviewer read → reveal & second look → route to WG), so a
  first-time visitor can see how a scope decision actually gets made, not
  just the result.
- Scope at a glance: a simple bar breakdown of in/out/mixed across
  reviewed use cases, plus a legend defining every status and scope label
  used elsewhere on the page in plain language.
- A list of claims currently awaiting a second reviewer (see
  `reviewer-workflow.md` — a claim can't close as out of scope / not yet
  actionable on one read alone).
- Tables: all use cases (with a scope column), unreviewed, unmapped, by
  theme, by working group, candidate taxonomy terms.
- Related use cases: explicitly linked by a reviewer, plus groupings by
  shared theme, taxonomy term, or standards gap. No embeddings or automated
  similarity for *relatedness* — see `design.md` for why that's deliberate
  for now. (Scope classification is a separate thing and does have an
  automated first pass, `classify_scope.py` — see below — but its guess is
  never shown to a reviewer until their own blind read is already saved,
  and it never decides anything by itself.)

Nothing on this page can be edited from the browser. Tagging still happens
through `review_use_case.py` (see `reviewer-workflow.md`).

## How it stays up to date

`.github/workflows/update-dashboard.yml` runs once a day (and on-demand via
the "Run workflow" button on the Actions tab) and:

1. Builds a fresh SQLite cache (`init_db.py`).
2. Loads the Working Group/theme roster from `curation/reference-data.yaml`
   (`load_reference_data.py`).
3. Syncs raw issue data from GitHub (`sync_github_issues.py`).
4. Applies committed reviewer curation from `curation/mappings.yaml`
   (`load_curation.py`).
5. Renders the static page (`generate_dashboard.py`).
6. Publishes it to GitHub Pages.

The SQLite file itself is never committed — it's rebuilt from scratch every
run, from GitHub (raw issues) and `curation/mappings.yaml` (reviewer
tagging), which is the actual source of truth for curated data.

## The automatic scope classifier is not part of this pipeline (yet)

`classify_scope.py` exists and runs today, but only when someone runs it by
hand with an `ANTHROPIC_API_KEY` set locally — it is **not** wired into
`update-dashboard.yml`. Adding it there means putting a paid API key into
this public repo's CI secrets, which is a real decision (cost, who holds
the key, whether a scheduled run against every new submission is wanted at
all) that hasn't been made yet. Until it is, the dashboard's scope numbers
reflect only use cases a human reviewer has actually looked at.

## One-time setup (repo admin)

GitHub Pages needs to be pointed at Actions once:
**Settings → Pages → Source → GitHub Actions**.

Until that's done, the workflow will fail at the `deploy-pages` step with a
"Pages not enabled" error — that's expected and not a bug in the workflow.
