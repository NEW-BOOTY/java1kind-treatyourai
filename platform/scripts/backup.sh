#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# Backup the TreatYourAI SQLite database (online-safe via sqlite3 .backup
# when available, else a plain copy while the server is stopped).
# Usage: scripts/backup.sh [db_path] [backup_dir]
set -euo pipefail
DB="${1:-${TREATYOURAI_DB:-./treatyourai.db}}"
DIR="${2:-./backups}"
mkdir -p "$DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$DIR/treatyourai-$STAMP.db"
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "$DB" ".backup '$OUT'"
else
  cp "$DB" "$OUT"
fi
echo "$OUT"
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
