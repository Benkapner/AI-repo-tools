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

### Installation

1. **Add your Gemini API key** as a repository or organization secret named `GEMINI_API_KEY`

2. **Copy the caller workflow** to your repo:
   ```bash
   mkdir -p .github/workflows
   cp caller-template/release.yml .github/workflows/release.yml
   ```
   Or copy the contents of [`caller-template/release.yml`](caller-template/release.yml) manually.

3. **Ensure your repo has:**
   - A version in `pyproject.toml` or `package.json`
   - A `CHANGELOG.md` (will be created if missing)

4. **If using branch protection:** Add `github-actions[bot]` to the bypass list so the agent can push version commits to main.

### Supported ecosystems

| Version file | Ecosystem |
|-------------|-----------|
| `pyproject.toml` | Python (PyPI) |
| `package.json` | Node.js (npm) |

The agent handles versioning, changelog, and tagging. Your repo's own publish workflow (e.g. PyPI trusted publisher, npm publish) handles the actual package publishing.
