# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS dependencies
WORKDIR /app/fedify-gateway
COPY fedify-gateway/package.json fedify-gateway/package-lock.json ./
RUN npm ci
COPY fedify-gateway/tsconfig.json ./tsconfig.json
COPY fedify-gateway/src ./src
RUN npm run check

FROM node:22-bookworm-slim AS runtime
ARG APP_VERSION=dev
LABEL org.opencontainers.image.title="discord-fediverse-bridge-fedify-gateway" \
      org.opencontainers.image.version="$APP_VERSION"

ENV NODE_ENV=production
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip python3-venv \
    && rm -rf /var/lib/apt/lists/*
COPY fedify-gateway/pyproject.toml fedify-gateway/uv.lock ./fedify-gateway/
# Keep the gateway's Python 3.11 helper on its own hash-checked dependency set.
RUN python3 -m venv /app/.venv \
    && /app/.venv/bin/pip install --no-cache-dir uv==0.13.9 \
    && /app/.venv/bin/uv export --locked --project /app/fedify-gateway --no-dev --no-emit-project --no-header --no-annotate -o /tmp/gateway-python-requirements.txt \
    && /app/.venv/bin/pip install --no-cache-dir --require-hashes -r /tmp/gateway-python-requirements.txt \
    && rm /tmp/gateway-python-requirements.txt
COPY VERSION ./VERSION
COPY pyproject.toml ./pyproject.toml
COPY src ./src
COPY --from=dependencies /app/fedify-gateway/node_modules ./fedify-gateway/node_modules
COPY fedify-gateway/package.json fedify-gateway/package-lock.json ./fedify-gateway/
COPY fedify-gateway/tsconfig.json ./fedify-gateway/tsconfig.json
COPY fedify-gateway/src ./fedify-gateway/src
COPY fedify-gateway/tests ./fedify-gateway/tests
RUN groupadd --gid 10001 bridge \
    && useradd --uid 10001 --gid bridge --home-dir /app --create-home bridge \
    && mkdir -p /data \
    && chown -R bridge:bridge /app /data

USER bridge
WORKDIR /app/fedify-gateway
VOLUME ["/data"]
EXPOSE 3000
CMD ["node", "./node_modules/tsx/dist/cli.mjs", "src/server.ts"]
