# AI Repo Tools

Reusable GitHub Actions workflows for AI-powered repository automation.

## Tools

### `/release` - Automated Release Agent

An LLM-powered release agent that analyzes merged PRs, proposes changelog entries and version bumps, and publishes releases on confirmation.

**Flow:**
1. Merge a PR
2. Comment `/release` on the merged PR
3. The agent analyzes the diff and proposes changelog entries + version bump
4. Review the proposal, request changes if needed
5. Comment `/release-confirm` to execute the release
6. The agent bumps the version, updates CHANGELOG.md, tags, and pushes
7. Your repo's existing publish workflow handles the actual publishing

**Commands:**
- `/release` - Analyze PR and propose a release
- `/release-confirm` - Execute the proposed release
- `/release-cancel` - Cancel a pending proposal

**Supported ecosystems:**

| Version file | Ecosystem |
|-------------|-----------|
| `pyproject.toml` | Python (PyPI) |
| `package.json` | Node.js (npm) |

The agent handles versioning, changelog, and tagging. Your repo's own publish workflow (e.g. PyPI trusted publisher, npm publish) handles the actual package publishing.

### `/complexity-review` - Over-Engineering Reviewer

An LLM-powered reviewer that scans PR diffs exclusively for unnecessary complexity — dead code, reinvented stdlib, unneeded abstractions, and things that can be shortened. Does not check for correctness, security, or performance.

**Flow:**
1. Open a PR
2. Comment `/complexity-review` on the PR
3. The agent analyzes the diff and posts findings as a comment
4. Each finding is one line: file, line, tag, what to cut, and what replaces it

**Tags:**
- `delete:` — Dead code, unused flexibility, speculative feature
- `stdlib:` — Hand-rolled logic the standard library already ships
- `native:` — Code doing what the platform/framework already does
- `yagni:` — Abstraction with one implementation, config nobody sets
- `shrink:` — Same logic, fewer lines
- `duplicate:` — Logic that already exists elsewhere in the codebase
- `wrap:` — Pass-through wrapper that delegates without adding logic

**Commands:**
- `/complexity-review` - Analyze PR for over-engineering

## Installation

### Prerequisites (shared by all tools)

1. **Install the [art-release](https://github.com/apps/art-release) GitHub App** on your repo
2. **Add these secrets** (org-level or per-repo):
   - `ART_GCP_WIF_PROVIDER` — GCP Workload Identity Federation provider
   - `ART_GCP_PROJECT_ID` — GCP project with Claude models enabled
   - `ART_APP_ID` — art-release GitHub App ID
   - `ART_APP_PRIVATE_KEY` — art-release GitHub App private key

### `/release`

1. **Copy the caller workflow** to your repo:
   ```bash
   mkdir -p .github/workflows
   cp caller-template/release.yml .github/workflows/release.yml
   ```
   Or copy the contents of [`caller-template/release.yml`](caller-template/release.yml) manually.

2. **Ensure your repo has:**
   - A version in `pyproject.toml` or `package.json`
   - A `CHANGELOG.md` (will be created if missing)

3. **If using branch protection:** Add `art-release[bot]` to the bypass list so the agent can push version commits to main.

### `/complexity-review`

1. **Copy the caller workflow** to your repo:
   ```bash
   mkdir -p .github/workflows
   cp caller-template/complexity-review.yml .github/workflows/complexity-review.yml
   ```
   Or copy the contents of [`caller-template/complexity-review.yml`](caller-template/complexity-review.yml) manually.
