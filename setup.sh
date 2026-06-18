#!/usr/bin/env bash
set -euo pipefail

# art-release setup script
# Usage: ./setup.sh <org>/<repo> --gcp-project <project-id> --wif-provider <provider>
#
# Requires:
#   - GH_TOKEN env var (fine-grained PAT with Contents, Variables, Secrets, Workflows, Administration)
#   - art-release GitHub App installed on the repo (https://github.com/apps/art-release)

APP_ID="4084662"
TOOLS_REPO="Benkapner/AI-repo-tools"
CALLER_URL="https://raw.githubusercontent.com/${TOOLS_REPO}/main/caller-template/release.yml"

usage() {
  cat <<EOF
Usage: $0 <org/repo> --gcp-project <project-id> --wif-provider <provider> --app-private-key <path-to-pem>

Example:
  $0 redhat-community-ai-tools/harness-eval-lab \\
    --gcp-project my-gcp-project \\
    --wif-provider projects/123/locations/global/workloadIdentityPools/my-pool/providers/github-com \\
    --app-private-key ~/art-release.pem

If --wif-provider and --gcp-project are omitted, the script tries to read
FULLSEND_GCP_WIF_PROVIDER and FULLSEND_GCP_PROJECT_ID from the repo's
existing secrets (reuses fullsend's GCP setup).
EOF
  exit 1
}

# Parse args
REPO=""
GCP_PROJECT=""
WIF_PROVIDER=""
APP_KEY_PATH=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --gcp-project) GCP_PROJECT="$2"; shift 2 ;;
    --wif-provider) WIF_PROVIDER="$2"; shift 2 ;;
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

if [ -z "$APP_KEY_PATH" ]; then
  echo "Error: --app-private-key is required (path to the .pem file)."
  exit 1
fi

if [ ! -f "$APP_KEY_PATH" ]; then
  echo "Error: private key file not found: $APP_KEY_PATH"
  exit 1
fi

echo "🔧 art-release setup for $REPO"
echo ""

# Step 1: Check app is installed
echo "• Checking art-release app installation..."
APP_INSTALLED=$(gh api "repos/${REPO}/installation" --jq '.app_slug' 2>/dev/null || echo "")
if [ "$APP_INSTALLED" != "art-release" ]; then
  echo "  ⚠ art-release app may not be installed on $REPO"
  echo "  Install it at: https://github.com/apps/art-release"
  echo "  Press Enter to continue anyway, or Ctrl+C to abort."
  read -r
fi
echo "  ✓ App check done"

# Step 2: Try to reuse fullsend's GCP config if not provided
if [ -z "$GCP_PROJECT" ] || [ -z "$WIF_PROVIDER" ]; then
  echo "• GCP config not provided, checking for fullsend secrets..."
  FS_PROJECT=$(gh api "repos/${REPO}/actions/variables/FULLSEND_GCP_PROJECT_ID" --jq '.value' 2>/dev/null || echo "")
  FS_WIF=$(gh api "repos/${REPO}/actions/variables/FULLSEND_GCP_WIF_PROVIDER" --jq '.value' 2>/dev/null || echo "")

  if [ -n "$FS_PROJECT" ] && [ -n "$FS_WIF" ]; then
    GCP_PROJECT="${GCP_PROJECT:-$FS_PROJECT}"
    WIF_PROVIDER="${WIF_PROVIDER:-$FS_WIF}"
    echo "  ✓ Reusing fullsend GCP config (project: $GCP_PROJECT)"
  else
    echo "  ✗ No fullsend config found. Provide --gcp-project and --wif-provider."
    exit 1
  fi
fi

# Step 3: Set secrets
echo "• Configuring repository secrets..."

echo "$GCP_PROJECT" | gh secret set ART_GCP_PROJECT_ID --repo "$REPO"
echo "$WIF_PROVIDER" | gh secret set ART_GCP_WIF_PROVIDER --repo "$REPO"
echo "$APP_ID" | gh secret set ART_APP_ID --repo "$REPO"
gh secret set ART_APP_PRIVATE_KEY --repo "$REPO" < "$APP_KEY_PATH"

echo "  ✓ Set 4 repository secrets"

# Step 4: Add the caller workflow
echo "• Writing caller workflow..."

WORKFLOW_DIR=$(mktemp -d)
gh api "repos/${REPO}/contents/.github/workflows/release.yml" \
  --method PUT \
  --field message="chore: add art-release caller workflow" \
  --field content="$(curl -sL "$CALLER_URL" | base64 -w0)" \
  --field branch="main" \
  > /dev/null 2>&1 || {
    # File might already exist, try update
    SHA=$(gh api "repos/${REPO}/contents/.github/workflows/release.yml" --jq '.sha' 2>/dev/null || echo "")
    if [ -n "$SHA" ]; then
      gh api "repos/${REPO}/contents/.github/workflows/release.yml" \
        --method PUT \
        --field message="chore: update art-release caller workflow" \
        --field content="$(curl -sL "$CALLER_URL" | base64 -w0)" \
        --field sha="$SHA" \
        --field branch="main" \
        > /dev/null
    else
      echo "  ✗ Failed to write workflow file. You may need to add it manually."
      echo "  Copy caller-template/release.yml to .github/workflows/release.yml"
    fi
  }
rm -rf "$WORKFLOW_DIR"

echo "  ✓ Wrote workflow file"

echo ""
echo "✓ art-release setup complete for $REPO"
echo ""
echo "Usage: comment /release on any merged PR to start a release."
echo ""
echo "Note: If branch protection is enabled, add art-release[bot]"
echo "to the bypass list in repo Settings > Rules."
