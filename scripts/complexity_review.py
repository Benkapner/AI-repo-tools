#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["google-genai>=1.0"]
# ///
"""Analyze a PR diff for unnecessary complexity (over-engineering review).

Usage:
    python complexity_review.py \
        --pr-title "feat: add watch mode" \
        --pr-description "Adds --watch flag..." \
        --pr-diff-file diff.txt \
        --output review.txt

Requires GEMINI_API_KEY or GOOGLE_API_KEY environment variable.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROMPT_TEMPLATE = Path(__file__).resolve().parent.parent / "prompts" / "complexity-review.md"
MODEL = "gemini-3.5-flash"
MAX_DIFF_CHARS = 100_000


def load_prompt() -> str:
    if not PROMPT_TEMPLATE.is_file():
        sys.exit(f"Prompt template not found: {PROMPT_TEMPLATE}")
    return PROMPT_TEMPLATE.read_text()


def call_gemini(prompt: str) -> str:
    from google import genai
    from google.genai import types

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        sys.exit("Set GEMINI_API_KEY or GOOGLE_API_KEY environment variable.")

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return response.text or ""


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

    print("Calling Gemini API...", file=sys.stderr)
    review_text = call_gemini(prompt)

    Path(args.output).write_text(review_text)
    print(f"Review written to {args.output}", file=sys.stderr)
    print(review_text)


if __name__ == "__main__":
    main()
