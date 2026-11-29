# Federation

The bridge connects Discord forum channels and user-owned feeds to selected
ActivityPub communities and Person actors. It supports Lemmy and
other threadiverse software, NodeBB categories, and selected Mastodon-style
replies.

## Protocols

- [ActivityPub](https://www.w3.org/TR/activitypub/) server-to-server delivery
  and [ActivityStreams 2.0](https://www.w3.org/TR/activitystreams-core/).
- [WebFinger](https://www.rfc-editor.org/rfc/rfc7033) for local actor discovery.
- HTTP signatures for authenticated inbox delivery. The gateway uses Fedify
  for signature verification and signing.
- Group federation conventions used by the threadiverse; the bridge does not
  claim complete [FEP-1b12](https://codeberg.org/fediverse/fep/src/branch/main/fep/1b12/fep-1b12.md) support.

## Actors and discovery

| Actor | Type | Canonical URL | Use |
| --- | --- | --- | --- |
| Bridge | `Service` | `/actors/services/{identifier}` | Follows remote communities on behalf of mapped Discord forums. |
| Registered user | `Person` | `/actors/users/{username}` | Authors Discord-originated posts/replies and follows remote Person actors. |
| Local community | `Group` | `/actors/communities/{slug}` | Represents a Discord-backed community and distributes its activity. |

Actors advertise their inbox, outbox, followers, shared inbox, and public keys.
The shared inbox is `/inbox`; actor inboxes are under each actor URL. WebFinger
resolves `acct:username@host` and `acct:!community@host`. A plain community
handle also resolves when no local user owns that name. The bridge-specific
`/.well-known/discord-fediverse-bridge/communities` endpoint lists public local
communities for discovery.

User outboxes expose supported stored activities. User and community followers
collections expose accepted followers. Service followers and outbox, and the
community outbox, are empty collections.

## Supported activities

Support is limited to mapped communities, registered users, and applicable
federation and community policies.

| Activity | Incoming | Outgoing |
| --- | --- | --- |
| `Follow`, `Undo(Follow)` | Follow or unfollow a local community or user. | Bridge Service follows remote communities; individual registered Person actors independently follow/unfollow remote Person actors. |
| `Accept(Follow)`, `Reject(Follow)` | Accept or reject a pending Follow of a remote community or Person. | Accept a Follow of a local community or user. |
| `Create(Page\|Article\|Note)` | Supported community posts and replies, public root Notes from accepted remote Person follows, and replies to retained Person posts. | User-authored `Page`/`Note` content and Person `Note` replies to retained conversations. |
| `Update`, `Delete` | Update or delete supported mapped content from its authorised owner. | Propagate supported content edits and deletions; user profile changes send `Update(Person)`. |
| `Announce` | Community distribution of supported `Create`, `Update`, or `Delete`; NodeBB also uses `Announce` of a `Note`/`Article` or its URL. | A local Group distributes supported creates, updates, and deletes to followers. |

Discord users must register before their posts or replies are federated. A
remote community Follow belongs to the bridge Service; a remote Person Follow
belongs to the subscribing registered Person actor. Content belongs to its
registered Person author. For locally hosted communities, a remote bridge's
accepted Service may authorise its own registered Person actors; content
updates and deletes still require the original owner.

An authenticated Group's `Announce(Update/Delete)` can change the copy shown
for that community while preserving the original Person's authorship and object.
Late Create or Update activities cannot restore a deleted community copy. An
older timestamped Update cannot roll back a newer timestamped update.

## Interoperability

- **Lemmy and threadiverse:** remote communities are `Group` actors; posts
  typically use `Page` and comments use `Note`. Community fanout uses
  `Announce`.
- **NodeBB:** categories are discovered through the categories API and
  verified as ActivityPub `Group` actors before following. Topics and replies
  use `Note`; the bridge uses `inReplyTo` and verified Group mappings to
  associate replies with topics. Outgoing NodeBB posts and replies include
  their conversation `context`.
- **Mastodon / remote Person:** registered users publish public Notes and can
  follow remote people. Accepted follows deliver new public Notes to Discord;
  replies use the registered author's Person identity, `inReplyTo`, and the
  original explicit recipients. This covers supported Note conversations;
  full Mastodon compatibility is not established.

A remote Follow requires a signed `Accept`. HTTP success for a Follow means the
request was received, rather than accepted. A peer can also acknowledge a
publication without displaying it when its own content rules reject the post.

## Delivery and limitations

The bridge stores mappings and delivery state to avoid loops and duplicate
sends. A delivery whose network outcome is unknown is not blindly retried;
remote delivery is not exactly once. Follow recovery requires confirmation of
the remote state before any local subscription state is changed.

Remote Person feeds receive new public content. Historical timelines, missing
earlier comments, and followers-only posts are not retrieved. Edits and deletions
of Discord webhook posts require the original webhook to remain available.

Remote Community posts/replies and remote Person-feed roots/replies render
raster images as Discord attachments. The bridge recognizes ActivityPub Image
and image-typed attachments, Markdown image links, known raster URL suffixes
and HTML `img` sources. It keeps the original source link, suppresses link
previews and replaces its own attachments on Update; removal or Delete clears
old files. Failed or disallowed downloads leave the text and source link.

Images must be publicly accessible over HTTPS on port 443. Supported files
are PNG, JPEG, GIF and WebP, with matching MIME and raster format. Limits are
four unique images per message, 5 MiB and 25 million pixels per image, five
seconds per download, and three redirects. Discord permissions still apply.
Upgrading the bridge does not add images to previously delivered messages.

The bridge does not implement ActivityPub client-to-server, NodeInfo, generic
boost handling, voting, likes, polls, reactions, or historical Discord channel
backfill. Discord attachment federation is not a complete media pipeline.
Delivery and deletion on independent remote servers cannot be guaranteed.

For setup and operation, see [deployment](DEPLOY.md). For routing and
registration boundaries, see the [README](../README.md).
