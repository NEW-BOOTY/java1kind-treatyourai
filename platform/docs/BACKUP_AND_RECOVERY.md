<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Backup and Recovery

The SQLite database file is the entire platform state (organizations, users, agents, events, feedback, evaluations, rewards, recognition, audit log, usage). Lose it without a backup and the data is gone. Production v1 KV data is separate and not covered by these scripts.

## Scripts

### `scripts/backup.sh`
Creates a timestamped, consistent backup of the database (using SQLite's online backup/`VACUUM INTO` semantics rather than copying a live WAL file raw), and reports the output path and size. Typical use:

```bash
cd platform
./scripts/backup.sh                 # default backup directory
./scripts/backup.sh /path/to/backups  # if the script accepts a target dir
```

Confirm exact arguments/defaults in the script header of your checkout.

### `scripts/restore.sh`
Restores a chosen backup over the configured database path. Destructive: stop the backend first, and take a fresh backup of the current database before restoring over it.

```bash
cd platform
# stop the backend first (Ctrl-C / supervisor stop)
./scripts/restore.sh /path/to/backups/<backup-file>
./start.sh
curl -s http://127.0.0.1:8765/health
```

## Verification

After every backup that matters, and after every restore:

1. `GET /health` returns OK.
2. Log in; check organization, agents, and recent recognition records are present.
3. `GET /v1/audit/verify` recomputes the hash chain successfully (tamper-evident check; not proof against a DB writer who re-chained).
4. `GET /v1/usage` counters look sane for the restore point.
5. Record backup filename, timestamp, size, and verification result in your ops log.

## Tested restore

- Backup → restore round-trip in this build: **PASS on 2026-12-27** — automated test created an org/user, ran scripts/backup.sh, deleted the live DB, ran scripts/restore.sh, and verified membership data plus audit-chain validity in the restored DB.
- A backup that has never been restore-tested is a hope, not a backup. Re-test after schema changes.

## Operational guidance

- Schedule backups (cron/systemd timer) at a frequency matching your data-loss tolerance; keep multiple generations (e.g. daily × 14, weekly × 8) and at least one copy off the host (3-2-1 where practical).
- Encrypt backups at rest and in transit; they contain password hashes, API-key hashes, and all tenant data.
- Restrict backup file permissions to the service/operator account.
- Before upgrades/migrations: fresh backup, test migration on a copy, then deploy (see DEPLOYMENT_GUIDE.md rollback).
- Disaster recovery is restore-to-last-backup on a fresh host: install Python 3.12, copy `platform/`, restore DB, start behind TLS. No other state to rebuild.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
