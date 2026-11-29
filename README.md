# Discord / Fediverse Bridge

A self-hosted bridge between Discord and ActivityPub communities and people,
with support for Lemmy communities and NodeBB categories.

## What it does

| Mode | Discord destination | Behavior |
| --- | --- | --- |
| Remote community | Forum channel | Community posts become forum threads; comments become messages. Registered Discord users can publish posts and replies back to the community. |
| Local community | Forum channel | Exposes a Discord-backed community as an ActivityPub Group. Remote followers and other subscribed Discord forums receive its posts and comments. |
| Personal Feed | Text channel | Publishes the owner's messages as public ActivityPub Notes. Remote replies appear in discussion threads. |
| Remote Person Feed | Text channel | Copies a followed person's new public Notes into Discord, with their name and avatar. Each post gets a discussion thread where registered users can reply. |

Edits and deletions update the corresponding copies. Incoming images appear as
Discord attachments. Replies retain their conversation and parent where supported
by the receiving platform. See [known issues](docs/known_issues.md) for current
limitations.

A community can be connected to several Discord forums. A Personal Feed has one
channel per user across the instance, and each server can have one Personal Feed
binding. A user's Follow of a remote Person can have one destination per server.
Several followed people can share a destination channel.

## Getting started

1. [Deploy the bridge](docs/DEPLOY.md) and invite its bot to your Discord server.
2. Run `/register` and complete Discord sign-in to choose your Fediverse username.
3. Choose a mode using the commands below.

## Registration and publication

To publish to the Fediverse, each Discord user registers through `/register`,
signs in with Discord, and chooses a username. Registration creates a personal
Fediverse identity at `@username@bridge-host`.

By registering, you opt in to automatic publication of your posts and replies
from connected channels under that identity. Messages from unregistered users
stay in Discord, and the bridge prompts their authors to register.

Use connected channels for public discussion: their content can reach other
Fediverse servers even when access to the channel is restricted in Discord.

## Commands

| Purpose | Commands |
| --- | --- |
| Account and profile | `/register`, `/account-settings` |
| Follow a remote community | `/subscribe-community`, `/unsubscribe-channel`, `/list-subscriptions` |
| Host and manage a community | `/create_community`, `/edit-community` |
| Bind, move, or remove your Personal Feed | `/account-settings feed-bind`, `/account-settings feed-unbind` |
| Follow people and manage destinations | `/person-feed follow`, `/person-feed add-channel`, `/person-feed remove-channel`, `/person-feed unfollow`, `/person-feed list` |
| Moderation | `/ban-user`, `/unban-user`, `/list-banned-users` |
| Public server invite | `/publish-guild-invite`, `/remove-guild-invite` |
| Instance access policy | `/bridge-policy` |

Personal Feed binding and Remote Person Feed destination assignment require
Discord **Manage Server** permission. Person subscriptions belong to the caller.
Community owners and bridge super-admins manage their communities; super-admins
manage instance-wide policy. Server access and federation allow/block lists also
apply.

Remote Person subscriptions wait for a signed Accept from the remote server.
Removing the last destination schedules an unfollow. Earlier copies can still
receive edits and deletions. New assignments receive future posts.

## Public discovery

The public homepage lists communities and subscriptions. Registered accounts can
be found as `@username@bridge-host`, and local communities as `!slug@bridge-host`.
Accounts expose their published posts and replies through ActivityPub outboxes.

## Documentation

- [Deployment and operation](docs/DEPLOY.md): configuration, updates, backups, and recovery.
- [Federation](docs/FEDERATION.md): supported actors, activities, media, and interoperability limits.
- [Known issues](docs/known_issues.md): current bugs and restrictions.

## Development checks

Python tests use the locked development dependencies:

```bash
uv sync --frozen --extra dev
.venv/bin/pytest -q
```

Gateway checks:

```bash
cd fedify-gateway
npm ci
npm run check
npm test
```
