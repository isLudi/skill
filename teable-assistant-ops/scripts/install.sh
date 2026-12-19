#!/bin/bash
set -e

UPGRADE=false
case "${1:-}" in
  '') ;;
  --upgrade) UPGRADE=true ;;
  *) printf 'Usage: install.sh [--upgrade]\n' >&2; exit 1 ;;
esac
if [ "$#" -gt 1 ]; then
  printf 'Usage: install.sh [--upgrade]\n' >&2
  exit 1
fi

echo "=== Teable CLI Setup ==="

INSTALL=true
if command -v teable &> /dev/null && [ "$UPGRADE" = false ]; then
  CURRENT_VERSION=$(teable --version 2>/dev/null || true)
  echo "✓ Reusing installed teable CLI (${CURRENT_VERSION:-unknown version})"
  echo "  Check the requested command with --help; existing installations are not upgraded automatically."
  INSTALL=false
fi

if [ "$INSTALL" = true ]; then
  METADATA="$(cd "$(dirname "$0")/.." && pwd)/metadata.json"
  if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is missing. See engines.node in $METADATA; select a supported Node environment, then retry." >&2
    exit 1
  fi
  CLI_VERSION=$(node -e 'const m=require(process.argv[1]);const v=m.engines?.teableCli;if(!/^\d+\.\d+\.\d+$/.test(v||""))process.exit(1);process.stdout.write(v)' "$METADATA")
  NODE_MIN_MAJOR=$(node -e 'const m=require(process.argv[1]);const v=/^>=(\d+)\.0\.0$/.exec(m.engines?.node||"");if(!v)process.exit(1);process.stdout.write(v[1])' "$METADATA")
  NODE_VERSION=$(node -p 'process.versions.node.split(".")[0]')
  if [ "$NODE_VERSION" -lt "$NODE_MIN_MAJOR" ]; then
    echo "ERROR: @teable/cli@$CLI_VERSION requires Node.js >= $NODE_MIN_MAJOR; found $(node -v). Existing installations were not changed." >&2
    exit 1
  fi
  npm install -g "@teable/cli@$CLI_VERSION"
  if [ "$(teable --version)" != "$CLI_VERSION" ]; then
    echo "ERROR: teable on PATH is not $CLI_VERSION after installation. Check PATH before retrying." >&2
    exit 1
  fi
  echo "✓ teable CLI $CLI_VERSION installed"
fi

ENDPOINT="${TEABLE_ENDPOINT:-https://os.baijia.com}"
echo ""
echo "=== Authentication ==="
if teable auth status &> /dev/null; then
  echo "✓ Already authenticated; verify the endpoint matches the intended deployment."
  teable auth status
else
  echo "Starting browser login..."
  teable auth login --endpoint "$ENDPOINT"
  echo "✓ Authentication complete"
fi

echo ""
echo "=== Verification ==="
teable --version
teable auth status
echo ""
echo "=== Done! Teable CLI is ready to use. ==="
