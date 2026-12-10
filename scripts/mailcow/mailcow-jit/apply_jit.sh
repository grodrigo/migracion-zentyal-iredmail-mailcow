#!/usr/bin/env bash
set -euo pipefail

MAILCOW_DIR="${MAILCOW_DIR:-/opt/mailcow-dockerized}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="$MAILCOW_DIR/data/web/inc/functions.auth.inc.php"
PATCH="$SCRIPT_DIR/mailcow_jit.patch"

if [[ ! -d "$MAILCOW_DIR" ]]; then
  echo "ERROR: Mailcow directory not found: $MAILCOW_DIR" >&2
  exit 1
fi

if [[ ! -f "$TARGET" ]]; then
  echo "ERROR: target file not found: $TARGET" >&2
  exit 1
fi

if [[ ! -f "$PATCH" ]]; then
  echo "ERROR: patch not found: $PATCH" >&2
  exit 1
fi

cd "$MAILCOW_DIR"

echo "Mailcow directory: $MAILCOW_DIR"
if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Installed commit: $(git rev-parse HEAD)"
  echo "Reference commit: d1feebf"
fi

BACKUP="${TARGET}.bak.$(date +%Y%m%d-%H%M%S)"
echo "Creating backup: $BACKUP"
cp "$TARGET" "$BACKUP"

echo "Checking patch with dry-run..."
if ! patch --dry-run -p1 < "$PATCH"; then
  echo
  echo "ERROR: patch does not apply cleanly."
  echo "The backup was not modified and remains at:"
  echo "  $BACKUP"
  echo
  echo "Review README.md and adapt the two integration points manually."
  exit 1
fi

echo "Applying patch..."
patch -p1 < "$PATCH"

echo "Recreating php-fpm-mailcow..."
docker compose up -d --force-recreate php-fpm-mailcow

echo
echo "JIT patch applied successfully."
echo "Backup: $BACKUP"
