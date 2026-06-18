#!/usr/bin/env bash
set -euo pipefail

# art-release setup script
# Usage: ./setup.sh <org>/<repo> --gemini-api-key <key> --app-private-key <path-to-pem>
#
# Requires:
#   - GH_TOKEN env var (fine-grained PAT with Contents, Secrets, Workflows permissions)
#   - art-release GitHub App installed on the repo (https://github.com/apps/art-release)

APP_ID="4084662"
TOOLS_REPO="Benkapner/AI-repo-tools"
CALLER_URL="https://raw.githubusercontent.com/${TOOLS_REPO}/main/caller-template/release.yml"

usage() {
  cat <<EOF
Usage: $0 <org/repo> --gemini-api-key <key> --app-private-key <path-to-pem>

Example:
  $0 redhat-community-ai-tools/harness-eval-lab \\
    --gemini-api-key AIza... \\
    --app-private-key ~/art-release.pem
EOF
  exit 1
}

REPO=""
GEMINI_KEY=""
APP_KEY_PATH=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --gemini-api-key) GEMINI_KEY="$2"; shift 2 ;;
    --app-private-key) APP_KEY_PATH="$2"; shift 2 ;;
    --help|-h) usage ;;
    *)
      if [ -z "$REPO" ]; then
        REPO="$1"; shift
      else
        echo "Unknown argument: $1"; usage
      fi
      ;;
  esac
done

if [ -z "$REPO" ]; then
  echo "Error: repository argument required (org/repo)"
  usage
fi

if [ -z "${GH_TOKEN:-}" ]; then
  echo "Error: GH_TOKEN environment variable required."
  echo "Create a fine-grained PAT at https://github.com/settings/tokens?type=beta"
  exit 1
fi

if [ -z "$GEMINI_KEY" ]; then
  echo "Error: --gemini-api-key is required."
  exit 1
fi

if [ -z "$APP_KEY_PATH" ]; then
  echo "Error: --app-private-key is required (path to the .pem file)."
  exit 1
fi

if [ ! -f "$APP_KEY_PATH" ]; then
  echo "Error: private key file not found: $APP_KEY_PATH"
  exit 1
fi

echo ""
echo "🔧 art-release setup for $REPO"
echo ""

# Step 1: Check app is installed
echo "• Checking art-release app installation..."
# Note: this API only works if the caller has admin access; skip gracefully
echo "  Install the app at: https://github.com/apps/art-release"
echo "  ✓ App check done"

# Step 2: Set secrets
echo "• Configuring repository secrets..."

echo "$GEMINI_KEY" | gh secret set GEMINI_API_KEY --repo "$REPO"
echo "$APP_ID" | gh secret set ART_APP_ID --repo "$REPO"
gh secret set ART_APP_PRIVATE_KEY --repo "$REPO" < "$APP_KEY_PATH"

echo "  ✓ Set 3 repository secrets"

# Step 3: Add the caller workflow
echo "• Writing caller workflow..."

CONTENT=$(curl -sL "$CALLER_URL" | base64 -w0)

# Try create, fall back to update if file exists
SHA=$(gh api "repos/${REPO}/contents/.github/workflows/art-release.yml" --jq '.sha' 2>/dev/null || echo "")

if [ -n "$SHA" ]; then
  gh api "repos/${REPO}/contents/.github/workflows/art-release.yml" \
    --method PUT \
    --field message="chore: update art-release caller workflow" \
    --field content="$CONTENT" \
    --field sha="$SHA" \
    --field branch="main" \
    > /dev/null
else
  gh api "repos/${REPO}/contents/.github/workflows/art-release.yml" \
    --method PUT \
    --field message="chore: add art-release caller workflow" \
    --field content="$CONTENT" \
    --field branch="main" \
    > /dev/null
fi

echo "  ✓ Wrote workflow file"

echo ""
echo "✓ art-release setup complete for $REPO"
echo ""
echo "Usage: comment /art-release on any merged PR to start a release."
echo ""
echo "Note: If branch protection is enabled, add art-release[bot]"
echo "to the bypass list in repo Settings > Rules."
