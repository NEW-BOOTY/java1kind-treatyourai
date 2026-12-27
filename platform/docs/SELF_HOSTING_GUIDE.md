<!-- Copyright © 2026 Devin B. Royal. All Rights Reserved. -->

# Self-Hosting Guide

TreatYourAI platform is designed to self-host simply: Python 3.12 stdlib only, one SQLite file, static dashboard. TECHNICAL_BETA — evaluate before trusting with production workloads. Production v1 (rewards.java1kind.xyz) is a separate static site and is unaffected by self-hosting the platform.

## Option A — No Docker (first-class)

```bash
cd platform
./start.sh
# open http://127.0.0.1:8765
```

Requirements: Python 3.12+. No pip installs, no build step. Stop with Ctrl-C. Data persists in the configured SQLite file (see env vars).

## Option B — Docker (optional, never required)

```bash
cd platform
docker build -t treatyourai .
docker run -p 8765:8765 -v treatyourai-data:/data treatyourai
# or docker compose up --build, if a compose file is present
```

Always mount a persistent volume for the data directory; without it, the database dies with the container.

## Environment variables

| Variable | Default (local) | Meaning |
|---|---|---|
| `TREATYOURAI_HOST` | `127.0.0.1` | Bind address |
| `TREATYOURAI_PORT` | `8765` | Bind port |
| `TREATYOURAI_DB` | `./treatyourai.db` | SQLite file path |

Confirm names/defaults against `start.sh`/app config in your checkout; config in code wins over this table. Keep secrets (API keys etc.) out of shell history and repos.

## Reverse proxy and TLS (required beyond localhost)

The backend serves plain HTTP and does not terminate TLS. For any non-localhost access, put a reverse proxy in front, e.g. Caddy:

```
rewards.example.com {
    reverse_proxy 127.0.0.1:8765
}
```

Or Nginx with a Let's Encrypt certificate, proxying to `127.0.0.1:8765` and forwarding `X-Forwarded-Proto`. Bind the backend to localhost only when proxied; never expose plain HTTP publicly. Set request body size limits and timeouts at the proxy as defense in depth.

## Persistent storage and operations

- The SQLite file (+ `-wal`/`-shm`) is the entire state. Put it on durable, backed-up storage; restrict file permissions to the service account.
- Back up with `scripts/backup.sh` on a schedule; test restores (BACKUP_AND_RECOVERY.md). Encrypt backups at rest.
- Run under a process supervisor (systemd, Docker restart policy, etc.) for unattended use; the app logs to stdout/stderr.
- Patch the OS and Python runtime; there are no third-party app dependencies to patch.
- Single-node by design: one backend process per database file. Do not point multiple hosts at one SQLite file over a network filesystem.

## First-run checklist

1. Start server, open dashboard, register the owner account (strong password; no MFA yet).
2. Create organization; invite members with least-privilege roles.
3. Create an API key per integration (secret shown once — store it in a secret manager).
4. Register an agent; issue a test recognition; verify `/health`, `/v1/usage`, `/v1/audit/verify`.
5. Configure TLS proxy before sharing the URL; configure backups before storing data you care about.

---
Copyright © 2026 Devin B. Royal. All Rights Reserved.
