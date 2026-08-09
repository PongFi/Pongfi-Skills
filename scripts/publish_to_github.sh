#!/usr/bin/env bash
set -euo pipefail

REPO_NAME="${REPO_NAME:-pongfi-skills}"
VISIBILITY="${VISIBILITY:-public}"
DESCRIPTION="Pongfi Skills — practical Agent Skills. Includes Pongfi Research for cross-platform, cross-niche social research powered by dynamic TikHub MCP tool discovery."

if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI (gh) is required."
  echo "macOS: brew install gh"
  echo "Then run: gh auth login"
  exit 2
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "GitHub CLI is not authenticated. Run: gh auth login"
  exit 3
fi

OWNER="$(gh api user --jq .login)"
REMOTE="https://github.com/${OWNER}/${REPO_NAME}.git"

echo "Publishing as ${OWNER}/${REPO_NAME} ..."

if gh repo view "${OWNER}/${REPO_NAME}" >/dev/null 2>&1; then
  echo "Repository already exists; using it."
else
  gh repo create "${OWNER}/${REPO_NAME}" \
    --"${VISIBILITY}" \
    --description "$DESCRIPTION" \
    --source . \
    --remote origin
fi

if ! git remote get-url origin >/dev/null 2>&1; then
  git remote add origin "$REMOTE"
fi

git push -u origin main
git push origin --tags

gh repo edit "${OWNER}/${REPO_NAME}" \
  --description "$DESCRIPTION" \
  --add-topic agent-skills \
  --add-topic social-media \
  --add-topic research \
  --add-topic tikhub \
  --add-topic mcp \
  --add-topic ai-agent || true

if gh release view v1.0.0 --repo "${OWNER}/${REPO_NAME}" >/dev/null 2>&1; then
  echo "Release v1.0.0 already exists."
else
  gh release create v1.0.0 \
    --repo "${OWNER}/${REPO_NAME}" \
    --title "Pongfi Research v1.0.0" \
    --notes-file RELEASE_NOTES_v1.0.0.md
fi

echo
echo "Published: https://github.com/${OWNER}/${REPO_NAME}"
echo "Install: npx -y skills@latest add ${OWNER}/${REPO_NAME} --skill pongfi-research"
