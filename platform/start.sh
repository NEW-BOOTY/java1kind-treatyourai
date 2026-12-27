#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# TreatYourAI platform — no-Docker start (Python 3.10+ stdlib only).
set -euo pipefail
cd "$(dirname "$0")"
export TREATYOURAI_HOST="${TREATYOURAI_HOST:-127.0.0.1}"
export TREATYOURAI_PORT="${TREATYOURAI_PORT:-8765}"
export TREATYOURAI_DB="${TREATYOURAI_DB:-$PWD/treatyourai.db}"
exec python3 run.py
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
