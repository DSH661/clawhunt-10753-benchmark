# Harbor environment image for #10753「星港行情走势数据看板」.
# NOTE: provided for Harbor / containerised runs; NOT executed on the authoring host (no Docker there).
# The authoring host verified everything natively on Windows 11 + Python 3.12.10 + Playwright 1.66.1 + Chrome 159 + Node v22.23.2
# (see task/docs/repro.md and logs/).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates git bash chromium fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir playwright==1.66.1 pillow==13.0.0

WORKDIR /workspace
COPY task/starter/ /workspace/
COPY task/TASK.md /workspace/TASK.md
COPY task/docs/ /workspace/docs/
COPY task/data/ /workspace/data/

ENV CHROME_PATH=/usr/bin/chromium
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080"]
