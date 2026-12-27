# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# Optional container path. Docker is NEVER required: ./start.sh runs the
# same code with plain Python 3.
FROM python:3.12-slim
WORKDIR /app
COPY app ./app
COPY dashboard ./dashboard
COPY run.py ./run.py
ENV TREATYOURAI_HOST=0.0.0.0 TREATYOURAI_PORT=8765 TREATYOURAI_DB=/data/treatyourai.db
VOLUME ["/data"]
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8765/health')" || exit 1
CMD ["python3", "run.py"]
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
