# syntax=docker/dockerfile:1
FROM python:3.12-slim AS runtime

ARG APP_VERSION=dev
LABEL org.opencontainers.image.title="discord-fediverse-bridge" \
      org.opencontainers.image.version="$APP_VERSION"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/vendor/discordops

WORKDIR /app

COPY pyproject.toml VERSION LICENSE uv.lock ./
COPY vendor/discordops ./vendor/discordops
COPY src ./src
COPY web ./web

# Export the locked runtime set with hashes. Install local packages without
# dependency resolution so their broad metadata bounds cannot replace it.
RUN apt-get update \
    && apt-get install --no-install-recommends -y openssl \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir uv==0.13.9 \
    && uv export --locked --no-dev --no-emit-project --no-header --no-annotate -o /tmp/runtime-requirements.txt \
    && python -m pip install --no-cache-dir --require-hashes -r /tmp/runtime-requirements.txt \
    && python -m pip install --no-cache-dir --no-deps . ./vendor/discordops \
    && rm /tmp/runtime-requirements.txt \
    && groupadd --gid 10001 bridge \
    && useradd --uid 10001 --gid bridge --home-dir /app --create-home bridge \
    && mkdir -p /data \
    && chown -R bridge:bridge /app /data

USER bridge
VOLUME ["/data"]
EXPOSE 8080
CMD ["python", "-m", "src.app"]
