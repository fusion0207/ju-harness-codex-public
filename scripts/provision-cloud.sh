#!/usr/bin/env bash
# Cloud-only CLI installation; never changes application manifests or auth.
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p /workspace/.tools/bin /workspace/.cache/npm /workspace/.runtime/claude
if [ -f /workspace/.tools/claude/package-lock.json ]; then
  npm --cache /workspace/.cache/npm ci --prefix /workspace/.tools/claude --no-audit --no-fund
else
  npm --cache /workspace/.cache/npm install --prefix /workspace/.tools/claude \
    --no-audit --no-fund --save-exact @anthropic-ai/claude-code@2.1.295
fi
cat > /workspace/.tools/bin/claude <<'WRAPPER'
#!/usr/bin/env bash
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:-/workspace/.runtime/claude}"
exec /workspace/.tools/claude/node_modules/.bin/claude "$@"
WRAPPER
chmod +x /workspace/.tools/bin/claude
/workspace/.tools/bin/claude --version
python3 "$root"/scripts/install_global.py --mode ancestor \
  --location /workspace --bin-dir /workspace/.tools/bin --codex /opt/codex/bin/codex \
  --watch-config /workspace/.tools/codex-watch.config.toml
python3 "$root"/scripts/sync_organization.py --check
python3 "$root"/scripts/dist_gpt.py
/workspace/.tools/bin/codex --version
python3 --version
git --version
