#!/usr/bin/env python3
"""Automatic first-pass scope classifier -- writes auto_* fields only.

Splits each unclassified use case into claims and scores each one against
the same tests a reviewer applies by hand (docs/reviewer-workflow.md,
"Checking scope and relevance"): the structural-mechanism test (identity
axis + behaviour/enforcement axis) and the WG-fit test against the real
Working Group roster.

This NEVER writes reviewer_verdict, second_reviewer_verdict, or anything
else a human owns -- only auto_verdict / auto_confidence / auto_rationale /
auto_matched_wg / auto_classified_at. A reviewer's own blind read always
happens first; see "Blind-then-reveal" in reviewer-workflow.md for why the
write/reveal order matters.

Two providers:
  --provider anthropic (default)  Requires ANTHROPIC_API_KEY in the
                                   environment or use-case-register/.env.
  --provider ollama                Requires a local Ollama server
                                   (`ollama serve`) and a pulled model
                                   (`ollama pull <model>`). No key, no
                                   network call leaves the machine.

Without the provider it needs, this exits with a clear error rather than
silently doing nothing.

Usage:
  python scripts/classify_scope.py --provider ollama --model phi4   # classify everything unclassified
  python scripts/classify_scope.py --provider ollama --model phi4 --issue 72
  python scripts/classify_scope.py --dry-run         # print what would be sent/written, call nothing
"""

import argparse
import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

import yaml

import _curation as curation
from _env import db_path, load_env

REGISTER_ROOT = Path(__file__).resolve().parent.parent
REFERENCE_DATA_PATH = REGISTER_ROOT / "curation" / "reference-data.yaml"

SYSTEM_PROMPT = """You are applying FG-TIDA WG0's scope-and-relevance test to a submitted \
use case, exactly as a human reviewer would (docs/reviewer-workflow.md, "Checking scope \
and relevance"). You do not decide anything final -- a human reviewer's own blind read is \
what actually settles a claim. Your output is a draft guess only.

Split the submission into distinct claims (most submissions have one; some, like a use \
case bundling an identity question with an unrelated compliance question, have more than \
one -- don't force a split that isn't really there).

For each claim, apply, in order:
1. Structural-mechanism test: does the claim's core mechanism involve EITHER (a) \
identity/authority -- establishing who's acting, whether they're authorized, or whether a \
claim about them can be checked (Attester/Verifier/Relying-Party, or grantor/grantee/scope/\
validity delegation shape) -- OR (b) behaviour/enforcement -- verifying or constraining an \
agent's GENERATED output against policy, where the need for that check depends on the agent \
being non-deterministic/generative (a deterministic rule-based system couldn't have this \
failure mode at all)?
2. WG-fit test: if (1) found a genuine mechanism, does it match one of the chartered \
Working Groups listed below? If yes, verdict is "in" and name the matching WG slug. If (1) \
found a genuine mechanism but it matches none of them, verdict is "not_yet_actionable".
3. If (1) found nothing on either axis, verdict is "out".

Chartered Working Groups:
{wg_roster}

Return ONLY a JSON array, one object per claim, no prose outside it:
[{{"claim_label": "...", "claim_summary": "...", "verdict": "in|out|not_yet_actionable", \
"confidence": 0.0-1.0, "matched_wg": "slug or null", "rationale": "one or two sentences"}}]

confidence is YOUR OWN doubt about this classification, not a property of the use case --
a genuinely ambiguous case should get a low confidence even if you ultimately pick a verdict.
"""


def load_wg_roster():
    data = yaml.safe_load(REFERENCE_DATA_PATH.read_text()) or {}
    lines = []
    for wg in data.get("working_groups", []):
        lines.append(f"- {wg['slug']}: {wg['name']}")
    return "\n".join(lines)


def _strip_code_fence(text):
    # Models sometimes wrap JSON in a fenced code block despite instructions.
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return text.strip()


def classify_one_anthropic(client, model, title, body, wg_roster):
    message = client.messages.create(
        model=model,
        max_tokens=2048,
        system=SYSTEM_PROMPT.format(wg_roster=wg_roster),
        messages=[{"role": "user", "content": f"Title: {title}\n\nSubmission body:\n{body}"}],
    )
    return json.loads(_strip_code_fence(message.content[0].text))


def classify_one_ollama(host, model, title, body, wg_roster):
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "system": SYSTEM_PROMPT.format(wg_roster=wg_roster),
        "prompt": f"Title: {title}\n\nSubmission body:\n{body}",
        "options": {"temperature": 0.0},
    }
    req = urllib.request.Request(
        f"{host}/api/generate",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        result = json.loads(resp.read())
    parsed = json.loads(_strip_code_fence(result["response"]))
    # --format json on Ollama guarantees a JSON *value*, not that it's our
    # array shape -- a model can legally return {"claims": [...]} instead.
    if isinstance(parsed, dict):
        for value in parsed.values():
            if isinstance(value, list):
                return value
        return [parsed]
    return parsed


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=int, help="classify (or re-classify) just this issue")
    parser.add_argument("--provider", choices=("anthropic", "ollama"), default="anthropic")
    parser.add_argument("--model", help="model id -- defaults to 'claude-sonnet-5' (anthropic) or requires an explicit value (ollama)")
    parser.add_argument("--ollama-host", default="http://localhost:11434")
    parser.add_argument("--dry-run", action="store_true", help="print what would be classified; call nothing, write nothing")
    args = parser.parse_args()
    if args.provider == "anthropic" and not args.model:
        args.model = "claude-sonnet-5"
    if args.provider == "ollama" and not args.model:
        sys.exit("--provider ollama requires --model (e.g. --model phi4) -- see `ollama list` for what's pulled")

    wg_roster = load_wg_roster()

    conn = sqlite3.connect(db_path())
    if args.issue:
        rows = conn.execute(
            "SELECT id, github_issue_number, title, body FROM use_cases WHERE github_issue_number = ?",
            (args.issue,),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT id, github_issue_number, title, body FROM use_cases
               WHERE id NOT IN (SELECT use_case_id FROM use_case_claims WHERE auto_verdict IS NOT NULL)
               ORDER BY github_issue_number"""
        ).fetchall()

    if not rows:
        print("nothing to classify")
        return 0

    if args.dry_run:
        print(f"would classify {len(rows)} use case(s): {[r[1] for r in rows]}")
        print("would send this WG roster as context:")
        print(wg_roster)
        return 0

    load_env()
    if args.provider == "anthropic":
        try:
            import anthropic
        except ImportError:
            sys.exit(
                "the 'anthropic' package isn't installed -- add it to requirements.txt and "
                "pip install, or run with --dry-run to see what this would do without it"
            )
        import os
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            sys.exit(
                "ANTHROPIC_API_KEY is not set (environment or use-case-register/.env) -- "
                "this classifier can't run without it. Run with --dry-run to preview without a key, "
                "or --provider ollama for a local model that needs no key."
            )
        client = anthropic.Anthropic(api_key=api_key)
    else:
        try:
            with urllib.request.urlopen(f"{args.ollama_host}/api/tags", timeout=5) as resp:
                pulled = {m["name"].split(":")[0] for m in json.loads(resp.read())["models"]}
        except Exception as e:
            sys.exit(f"can't reach Ollama at {args.ollama_host} -- is 'ollama serve' running? ({e})")
        if args.model.split(":")[0] not in pulled:
            sys.exit(f"model '{args.model}' isn't pulled -- run `ollama pull {args.model}` first. Pulled: {sorted(pulled)}")

    for use_case_id, issue_number, title, body in rows:
        try:
            if args.provider == "anthropic":
                claims = classify_one_anthropic(client, args.model, title, body or "", wg_roster)
            else:
                claims = classify_one_ollama(args.ollama_host, args.model, title, body or "", wg_roster)
        except Exception as e:
            print(f"warning: #{issue_number} failed to classify: {e}", file=sys.stderr)
            continue

        # A model can return valid JSON in a completely different shape
        # than asked (observed with phi4/ollama: it ignored the task and
        # invented its own schema). Validate before writing anything for
        # this use case, rather than letting one malformed claim crash the
        # whole batch partway through, or silently writing garbage.
        if not isinstance(claims, list) or not claims or any(
            not isinstance(c, dict) or "claim_label" not in c or "verdict" not in c
            for c in claims
        ):
            print(f"warning: #{issue_number} returned an unexpected shape, skipping: {str(claims)[:200]}", file=sys.stderr)
            continue

        for claim in claims:
            rationale = claim.get("rationale") or ""
            curation.apply_claim_update(
                conn, use_case_id, claim["claim_label"],
                {
                    "claim_summary": claim.get("claim_summary"),
                    "auto_verdict": claim["verdict"],
                    "auto_confidence": claim.get("confidence"),
                    "auto_rationale": f"[{args.provider}/{args.model}] {rationale}",
                    "auto_matched_wg": claim.get("matched_wg"),
                },
            )
            conn.execute(
                "UPDATE use_case_claims SET auto_classified_at = datetime('now') "
                "WHERE use_case_id = ? AND claim_label = ?",
                (use_case_id, claim["claim_label"]),
            )
        conn.commit()
        print(f"classified #{issue_number}: {len(claims)} claim(s)")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
