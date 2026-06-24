#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["anthropic[vertex]>=0.40"]
# ///
"""Analyze a PR diff and propose changelog entries + version bump type.

Usage:
    python analyze_pr.py \
        --pr-title "feat: add watch mode" \
        --pr-description "Adds --watch flag..." \
        --pr-diff-file diff.txt \
        --output proposal.json

    # With revision context (for feedback loop):
    python analyze_pr.py \
        --pr-title "feat: add watch mode" \
        --pr-description "Adds --watch flag..." \
        --pr-diff-file diff.txt \
        --previous-proposal '{"bump_type": "minor", ...}' \
        --user-feedback "remove the second entry" \
        --output proposal.json

Requires ANTHROPIC_VERTEX_PROJECT_ID and CLOUD_ML_REGION environment variables.
GCP credentials via GOOGLE_APPLICATION_CREDENTIALS (set by WIF auth).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

PROMPT_TEMPLATE = Path(__file__).resolve().parent.parent / "prompts" / "release-analyze.md"
MODEL = "claude-sonnet-4-6-20250514"
MAX_DIFF_CHARS = 100_000


def load_prompt() -> str:
    if not PROMPT_TEMPLATE.is_file():
        sys.exit(f"Prompt template not found: {PROMPT_TEMPLATE}")
    return PROMPT_TEMPLATE.read_text()


def build_revision_context(previous_proposal: str | None, user_feedback: str | None) -> str:
    if not previous_proposal and not user_feedback:
        return ""

    parts = ["## Revision Context\n"]
    parts.append("The user has reviewed a previous proposal and requested changes.\n")

    if previous_proposal:
        parts.append(f"**Previous proposal:**\n```json\n{previous_proposal}\n```\n")

    if user_feedback:
        parts.append(f"**User feedback:**\n{user_feedback}\n")

    parts.append("Apply the user's feedback to produce a revised proposal. Keep entries the user did not comment on.\n")
    return "\n".join(parts)


def call_llm(prompt: str) -> str:
    import anthropic

    project_id = os.environ.get("ANTHROPIC_VERTEX_PROJECT_ID")
    region = os.environ.get("CLOUD_ML_REGION")

    if not project_id:
        sys.exit("Set ANTHROPIC_VERTEX_PROJECT_ID environment variable.")
    if not region:
        sys.exit("Set CLOUD_ML_REGION environment variable.")

    client = anthropic.AnthropicVertex(
        region=region,
        project_id=project_id,
    )
    message = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        temperature=0.2,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


def parse_response(text: str) -> dict:
    json_match = re.search(r"```json\s*\n(.*?)\n\s*```", text, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(1))

    json_match = re.search(r"\{.*\}", text, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(0))

    sys.exit(f"Could not parse JSON from LLM response:\n{text[:500]}")


def validate_proposal(data: dict) -> None:
    if data.get("skip_release"):
        if "skip_reason" not in data:
            sys.exit("LLM response has skip_release=true but missing 'skip_reason' field.")
        return

    if "bump_type" not in data:
        sys.exit("LLM response missing 'bump_type' field.")
    if data["bump_type"] not in ("patch", "minor", "major"):
        sys.exit(f"Invalid bump_type: {data['bump_type']!r}")
    if "entries" not in data or not isinstance(data["entries"], list):
        sys.exit("LLM response missing 'entries' list.")
    valid_sections = {"Added", "Changed", "Fixed", "Removed"}
    for entry in data["entries"]:
        if "section" not in entry or "description" not in entry:
            sys.exit(f"Entry missing section or description: {entry}")
        if entry["section"] not in valid_sections:
            sys.exit(f"Invalid section {entry['section']!r}. Must be one of: {valid_sections}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze PR and propose release changelog.")
    parser.add_argument("--pr-title", required=True)
    parser.add_argument("--pr-description", default="")
    parser.add_argument("--pr-diff-file", required=True, help="Path to file containing the PR diff.")
    parser.add_argument("--previous-proposal", default=None, help="JSON string of previous proposal (for revisions).")
    parser.add_argument("--user-feedback", default=None, help="User feedback on previous proposal.")
    parser.add_argument("--output", required=True, help="Path to write the proposal JSON.")
    args = parser.parse_args()

    pr_diff = Path(args.pr_diff_file).read_text()
    if len(pr_diff) > MAX_DIFF_CHARS:
        pr_diff = pr_diff[:MAX_DIFF_CHARS] + f"\n\n... (truncated, {len(pr_diff)} total chars)"

    template = load_prompt()
    revision_context = build_revision_context(args.previous_proposal, args.user_feedback)

    prompt = template.format(
        revision_context=revision_context,
        pr_title=args.pr_title,
        pr_description=args.pr_description or "(no description)",
        pr_diff=pr_diff,
    )

    print("Calling Claude on Vertex AI...", file=sys.stderr)
    response_text = call_llm(prompt)

    proposal = parse_response(response_text)
    validate_proposal(proposal)

    Path(args.output).write_text(json.dumps(proposal, indent=2))
    print(f"Proposal written to {args.output}", file=sys.stderr)
    print(json.dumps(proposal, indent=2))


if __name__ == "__main__":
    main()
