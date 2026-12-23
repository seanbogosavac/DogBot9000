# Setup container
FROM python:3.15-slim
WORKDIR /app

# Unprivileged user the bot runs as when the mounted folder doesn't have an owner (see docker/entrypoint.sh)
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /app/pic/secret /app/logs \
    && chown -R app:app /app/pic /app/logs

# ffmpeg extracts one frame from the live photos (short videos) uploaded from iPhones
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Install the project and its dependencies
COPY pyproject.toml README.md LICENSE ./
COPY dogbot ./dogbot
RUN pip install --no-cache-dir . && rm -rf build *.egg-info

COPY docker/entrypoint.sh ./docker-entrypoint.sh
RUN chmod +x docker-entrypoint.sh

# Deployed version, passed by the deploy workflow (see .github/workflows/deploy.yml).
# Declared after the install layer so a new version doesn't invalidate the pip cache.
ARG APP_VERSION=dev
ARG APP_COMMIT=unknown
ENV APP_VERSION=$APP_VERSION APP_COMMIT=$APP_COMMIT

# The package is installed in site-packages, so don't derive the folders from its location
ENV PICTURES_DIR=/app/pic \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8080 \
    LOG_FILE=/app/logs/log.txt

EXPOSE 8080

# The web page answering means the bot process is alive (discord.py reconnects by itself)
HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ['WEB_PORT'], timeout=4)"]

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["python", "-m", "dogbot"]
