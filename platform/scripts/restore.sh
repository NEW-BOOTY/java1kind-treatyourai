#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# Restore a TreatYourAI SQLite backup. Stop the server first.
# Usage: scripts/restore.sh <backup_file> [db_path]
# The current DB (if any) is preserved as <db_path>.pre-restore-<stamp>.
set -euo pipefail
BACKUP="${1:?usage: restore.sh <backup_file> [db_path]}"
DB="${2:-${TREATYOURAI_DB:-./treatyourai.db}}"
[ -f "$BACKUP" ] || { echo "backup not found: $BACKUP" >&2; exit 1; }
if [ -f "$DB" ]; then
  cp "$DB" "$DB.pre-restore-$(date -u +%Y%m%dT%H%M%SZ)"
fi
cp "$BACKUP" "$DB"
rm -f "$DB-wal" "$DB-shm"
echo "restored $BACKUP -> $DB"
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
