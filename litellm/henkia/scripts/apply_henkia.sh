#!/usr/bin/env bash
# Re-apply the deterministic parts of the Henkia fork after merging upstream.
# Idempotent: safe to run repeatedly.
#
# What it does:
#   1. Removes the commercially licensed enterprise components that upstream
#      reintroduces on merge (the litellm/enterprise/ directory and its symlink).
#   2. Regenerates the Henkia-branded bundled logo/favicon assets.
#
# What it does NOT do (resolve these by hand, guided by
# litellm/henkia/HENKIA_CUSTOMIZATION.md): source-code and packaging edits
# (pyproject.toml, Dockerfile, Makefile, globals.css, layout.tsx, proxy_server.py).
# Those live in version control and only need attention when a merge conflicts.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$REPO_ROOT"

echo "[henkia] removing enterprise components if present"
# Order matters: the symlink points into the real dir.
[ -L "litellm/proxy/enterprise" ] && rm -f "litellm/proxy/enterprise" || true
[ -e "litellm/enterprise" ] && rm -rf "litellm/enterprise" || true
[ -d "tests/unit/enterprise" ] && rm -rf "tests/unit/enterprise" || true

echo "[henkia] regenerating branded assets"
bash "$REPO_ROOT/litellm/henkia/scripts/generate_assets.sh"

echo "[henkia] done. Review HENKIA_CUSTOMIZATION.md for any source conflicts, then:"
echo "         uv lock   # if pyproject changed"
echo "         (cd litellm/ui/litellm-dashboard && npm ci && npm run build)   # rebuild UI"
