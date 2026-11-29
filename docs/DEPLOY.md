# Deployment

Run commands from the project root. Production uses published container images;
a development instance can build the current working tree.

## First start

You need Docker Compose, a Discord bot, and a public HTTPS domain pointing to the
host. Enable **Message Content Intent** for the bot in the Discord Developer
Portal so it can read posts and replies.

Create the environment file:

```bash
cp .env.example .env
```

Set the following values, using a published release for `BRIDGE_VERSION`:

```env
COMPOSE_PROJECT_NAME=discord-bridge-prod
COMPOSE_ENV_FILE=.env
BRIDGE_VERSION=replace-with-published-version
BRIDGE_IMAGE=ghcr.io/denikryt/discord-fediverse-bridge
GATEWAY_IMAGE=ghcr.io/denikryt/discord-fediverse-bridge-gateway
PUBLIC_BASE_URL=https://bridge.example.com
DISCORD_TOKEN=replace-me
FEDIFY_SHARED_SECRET=replace-with-a-long-random-value
BRIDGE_PUBLISHED_PORT=8081
GATEWAY_PUBLISHED_PORT=3000
BRIDGE_DATA_VOLUME=discord-fediverse-bridge-data
BACKUP_HOST_DIR=./backups
```

Set `DISCORD_OAUTH_CLIENT_ID` and `DISCORD_OAUTH_CLIENT_SECRET` for registration.
Register `https://bridge.example.com/auth/discord/callback` as the OAuth redirect
URL in Discord, using your actual public domain.

Start the services:

```bash
./scripts/deploy.sh --env-file .env
```

The helper prepares backup directory permissions, pulls the selected images, and
starts the containers. The bridge and gateway listen on localhost at the
published ports. Configure your HTTPS reverse proxy using
[`fedify-gateway/nginx.conf`](../fedify-gateway/nginx.conf) as the routing template.
It routes registration and dashboard requests to the bridge and ActivityPub
requests to the gateway, and blocks public access to internal routes.

On a host with nginx and certbot installed, the helper can configure the nginx
site and certificate:

```bash
./scripts/deploy.sh --env-file .env --with-nginx
```

To manage the reverse proxy as a container, use
[`compose.nginx.yaml`](../compose.nginx.yaml) with `compose.yaml`; configure its
TLS certificate directory and published ports as described in `.env.example`.

### Check startup

```bash
docker compose --env-file .env ps
docker compose --env-file .env logs --tail=100 bridge fedify-gateway backup
curl -fsS http://127.0.0.1:8081/healthz
curl -fsS http://127.0.0.1:3000/healthz
```

Confirm the bridge is healthy, both health endpoints respond, and the public
homepage opens at `PUBLIC_BASE_URL`. A successful backup logs `backup created`.

## Discord permissions

Grant the bot **View Channel**, **Read Message History**, **Send Messages**, and
**Send Messages in Threads** in connected channels. Forum delivery needs
permission to create posts. Remote Person Feed channels also need **Manage
Webhooks** and **Create Public Threads**.

Keep bot-created webhooks available: earlier Person Feed posts require their
original webhook for edits and deletion. Moving or removing a feed assignment
changes future delivery; existing channel history is not copied to its replacement.

## Build a development instance

```bash
cp .env.dev.example .env.dev
```

Use a separate public domain, Discord bot, shared secret, Compose project, ports,
data volume, and backup directory. Set `COMPOSE_ENV_FILE=.env.dev`; the example
already selects separate development image names and ports.

```bash
./scripts/deploy.sh --env-file .env.dev --build --with-nginx
```

`--build` builds the current working tree, including uncommitted changes. Omit
`--with-nginx` when your reverse proxy is already configured. The equivalent
manual Compose command is shown below. For manual startup, prepare the backup
directory permissions as described under [Backup permission errors](#backup-permission-errors).

```bash
docker compose --env-file .env.dev -f compose.yaml -f compose.build.yaml up -d --build
```

`build` alone creates images. `up --build` also starts or recreates services using
those images. `--force-recreate` recreates containers using the selected images;
include `--build` when the source code needs to be rebuilt.

## Update a published deployment

Keep the checkout's deployment files aligned with the release. Create a complete
backup before updating, then change `BRIDGE_VERSION` in the instance's environment
file. Keep its existing `COMPOSE_PROJECT_NAME` and `BRIDGE_DATA_VOLUME` to reuse
its data.

For a schema upgrade, first stop all processes using the database, including
older workers and their restart supervisors:

```bash
docker compose --env-file .env stop bridge fedify-gateway backup
```

Pull and start the selected release:

```bash
./scripts/deploy.sh --env-file .env
```

Check startup as above. Manual Compose deployment can use:

```bash
docker compose --env-file .env -f compose.yaml up -d --pull always
```

Include the same reverse-proxy Compose override used when creating the instance.
A warning that an existing named volume was created outside Compose does not
replace or erase that volume. Confirm its actual mount with:

```bash
docker inspect "$(docker compose --env-file .env ps -q bridge)" --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
```

### SQLite upgrades

The current schema is v2. Startup upgrades the released v0.1.0 schema through
`v0 → v1 → v2`, or upgrades a supported v1 database to v2. Fresh deployments
create v2 directly. Migration backups are saved under `/data/backups/migrations/`.

An unknown or partially upgraded schema stops startup. Keep the services stopped
and investigate a copy, or restore a verified backup. An earlier binary may
require the matching pre-upgrade backup to run again.

Some development databases also report v2 but have an older schema. Two offline
tools support specific development snapshots:

- `scripts.align_dev_v2_group_view_timestamps` accepts the CP49 Group-view schema.
- `scripts.align_dev_v2_assignments` accepts an otherwise current schema missing
  the per-Follow, per-server destination constraint.

After stopping all writers and backing up the database and profile media, use the
applicable tool in the project's Python environment:

```bash
.venv/bin/python -m scripts.align_dev_v2_group_view_timestamps \
  --source /path/to/stopped-dev.db \
  --output /path/to/aligned-dev.db \
  --offline-confirmed
```

For the assignment-only variant, substitute
`scripts.align_dev_v2_assignments`. Both tools validate their supported input and
write a separate verified database, preserving the source. Replace the stopped
development database only after checking the output. Other historical development
schemas require a supported backup or a fresh database.

## Backups and recovery

Automatic backups go to `BACKUP_HOST_DIR`. `BACKUP_INTERVAL_SECONDS` defaults to
86400 and `BACKUP_RETENTION_COUNT` to 14. Complete archives include the SQLite
database and profile images; restore them together.

Create a complete backup immediately:

```bash
docker compose --env-file .env run --rm --no-deps backup \
  python -m src.db.backup backup \
  --database /data/bridge.db \
  --media-root /data/profile-media \
  --deployment-lock /data/deployment-state.lock \
  --media-lock /data/profile-media.lock \
  --output-dir /backups
```

For recovery, stop the services, then restore the chosen archive:

```bash
docker compose --env-file .env stop bridge fedify-gateway backup
docker compose --env-file .env run --rm --no-deps backup \
  python -m src.db.backup restore \
  --database /data/bridge.db \
  --media-root /data/profile-media \
  --deployment-lock /data/deployment-state.lock \
  --source /backups/replace-with-backup.tar.gz
```

Set `BRIDGE_VERSION` to the intended application version and start it with the
deploy helper. Migration archives can be restored with the same command using
`--source /data/backups/migrations/replace-with-backup.tar.gz`.

### Backup permission errors

The container runs as UID/GID `10001:10001`. If logs show `Permission denied` for
`/backups`, make the configured host directory writable by that user. For
`BACKUP_HOST_DIR=./backups`:

```bash
sudo chown 10001:10001 ./backups
docker compose --env-file .env restart backup
docker compose --env-file .env logs --since=5m backup
```

Use the actual directory configured for the instance. The deploy helper also
prepares these permissions automatically.

## Maintenance and shutdown

`bridge-user-deliveries --help` describes delivery inspection and explicit retry
operations. `bridge-profile-media --help` describes profile-image cleanup. Run
these in the application environment with the instance's database and media paths.
An ambiguous send requires evidence of the original delivery before retrying it.

Stop and remove the containers while retaining the data volume:

```bash
docker compose --env-file .env down
```

Use `.env.dev` for development. Include any Compose overrides used for startup.
Adding `-v` deletes the project's managed volumes, including the database.
