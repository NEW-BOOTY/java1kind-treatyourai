# Copyright © 2026 Devin B. Royal. All Rights Reserved.
#!/usr/bin/env python3
"""TreatYourAI platform entry point (no-Docker path).

Usage: python3 run.py   (configuration via TREATYOURAI_* env vars, see
.env.example). Serves the dashboard at / and the API under /v1.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import MATURITY, __version__
from app.config import Config
from app.http_api import serve


def main():
    config = Config.from_env()
    server, _api = serve(config)
    print("TreatYourAI platform %s (%s) listening on http://%s:%d"
          % (__version__, MATURITY, config.host, config.port))
    print("Dashboard: http://%s:%d/  API: http://%s:%d/v1  Health: /health"
          % (config.host, config.port, config.host, config.port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
