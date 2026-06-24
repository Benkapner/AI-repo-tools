# AI Repo Tools

Reusable GitHub Actions workflows for AI-powered repository automation.

## Tools

### `/art-release` - Automated Release Agent

An LLM-powered release agent that analyzes merged PRs, decides whether a release is needed, proposes changelog entries and version bumps, and publishes releases on confirmation.

**Flow:**
1. Merge a PR
2. Comment `/art-release` on the merged PR
3. The agent analyzes the diff:
   - If the changes are docs-only, CI config, or non-user-facing, it reports "no release needed"
   - Otherwise, it proposes changelog entries + version bump
4. Review the proposal, request changes if needed
5. Comment `/art-release-confirm` to execute the release
6. The agent bumps the version, updates CHANGELOG.md (if it exists), tags, pushes, and creates a GitHub Release
7. Your repo's existing publish workflow handles the actual publishing (triggered by the new tag)

**Commands:**
- `/art-release` - Analyze PR and propose a release
- `/art-release-confirm` - Execute the proposed release
- `/art-release-cancel` - Cancel a pending proposal

**Features:**
- Automatically decides if a release is warranted (skips docs-only, CI-only changes)
- Creates GitHub Releases with formatted release notes
- Works with or without CHANGELOG.md (if present, updates it; if not, skips it)
- Works with or without a version file (falls back to tag-only releases)
- Feedback loop: reply with changes and the agent revises the proposal

### Supported ecosystems

| Version file | Ecosystem |
|-------------|-----------|
| `pyproject.toml` | Python (PyPI) |
| `package.json` | Node.js (npm) |
| (none) | Tag-only releases |

## Installation

### Prerequisites

- **GCP project** with Claude models enabled in Vertex AI
- **WIF provider** (Workload Identity Federation) that trusts your GitHub org
- **art-release GitHub App** installed on your repo
- **Fine-grained GitHub PAT** with: Contents, Secrets, Variables, Workflows, Administration (Read and write)

### Quick start with the CLI

1. Download the `art` binary from [GitHub Releases](https://github.com/Benkapner/AI-repo-tools/releases)

2. Add the IAM binding for your repo in GCP:
   - Go to your GCP project's IAM page
   - Grant `roles/aiplatform.user` to:
     ```
     principalSet://iam.googleapis.com/<your-wif-pool>/attribute.repository/<your-org>/<your-repo>
     ```

3. Export your GitHub token:
   ```bash
   export GH_TOKEN="<your-fine-grained-token>"
   ```

4. Run the setup:
   ```bash
   art setup <org/repo> \
     --gcp-project <your-gcp-project-id> \
     --gcp-wif-provider <your-wif-provider> \
     --gcp-region us-east5 \
     --app-private-key path/to/art-release.pem
   ```

5. Test by merging a PR and commenting `/art-release`

### What the CLI does

1. Sets 4 repository secrets: `ART_GCP_PROJECT_ID`, `ART_GCP_WIF_PROVIDER`, `ART_APP_ID`, `ART_APP_PRIVATE_KEY`
2. Sets 1 repository variable: `ART_GCP_REGION`
3. Writes the caller workflow to `.github/workflows/art-release.yml`

Re-running is safe: the CLI updates existing values without duplicating.

### Manual installation

If you prefer not to use the CLI:

1. Copy `caller-template/release.yml` to `.github/workflows/art-release.yml` in your repo
2. Set the repository secrets and variable listed above manually
3. Set up the GCP IAM binding

## Infrastructure

The release agent uses **Claude Sonnet on Vertex AI** for analysis, authenticated via **Workload Identity Federation** (no API keys stored in repos).

**Auth flow:** GitHub Actions OIDC token -> WIF -> GCP access token -> Vertex AI (Claude)

This follows the same infrastructure pattern as [fullsend](https://github.com/fullsend-ai/fullsend).
