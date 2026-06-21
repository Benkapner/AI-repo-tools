#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["anthropic[vertex]>=0.40"]
# ///
"""Analyze a PR diff for unnecessary complexity (over-engineering review).

Usage:
    python complexity_review.py \
        --pr-title "feat: add watch mode" \
        --pr-description "Adds --watch flag..." \
        --pr-diff-file diff.txt \
        --output review.txt

Authenticates via GCP Application Default Credentials (Workload Identity Federation).
Set CLOUD_ML_REGION and ANTHROPIC_VERTEX_PROJECT_ID env vars.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROMPT_TEMPLATE = Path(__file__).resolve().parent.parent / "prompts" / "complexity-review.md"
MODEL = "claude-sonnet-4-20250514"
MAX_DIFF_CHARS = 100_000


def load_prompt() -> str:
    if not PROMPT_TEMPLATE.is_file():
        sys.exit(f"Prompt template not found: {PROMPT_TEMPLATE}")
    return PROMPT_TEMPLATE.read_text()


def call_llm(prompt: str) -> str:
    import anthropic

    region = os.environ.get("CLOUD_ML_REGION", "us-east5")
    project_id = os.environ.get("ANTHROPIC_VERTEX_PROJECT_ID")
    if not project_id:
        sys.exit("Set ANTHROPIC_VERTEX_PROJECT_ID environment variable.")

    client = anthropic.AnthropicVertex(region=region, project_id=project_id)
    message = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text


def main() -> None:
    parser = argparse.ArgumentParser(description="Review PR diff for unnecessary complexity.")
    parser.add_argument("--pr-title", required=True)
    parser.add_argument("--pr-description", default="")
    parser.add_argument("--pr-diff-file", required=True, help="Path to file containing the PR diff.")
    parser.add_argument("--output", required=True, help="Path to write the review output.")
    args = parser.parse_args()

    pr_diff = Path(args.pr_diff_file).read_text()
    if len(pr_diff) > MAX_DIFF_CHARS:
        pr_diff = pr_diff[:MAX_DIFF_CHARS] + f"\n\n... (truncated, {len(pr_diff)} total chars)"

    template = load_prompt()
    prompt = template.format(
        pr_title=args.pr_title,
        pr_description=args.pr_description or "(no description)",
        pr_diff=pr_diff,
    )

    print("Calling Claude via Vertex AI...", file=sys.stderr)
    review_text = call_llm(prompt)

    Path(args.output).write_text(review_text)
    print(f"Review written to {args.output}", file=sys.stderr)
    print(review_text)


if __name__ == "__main__":
    main()
