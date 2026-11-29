# Known issues

- `/subscribe-community` can complete a subscription but fail to respond when the Discord interaction expires during the operation. Check `/list-subscriptions` before repeating it.
- Edits or deletions that fail on a local community's subscribed Discord forum may require reprocessing the event to reach that forum.
- Removing a bot-created Incoming webhook prevents the bridge from editing or deleting root posts previously delivered through that webhook.
- NodeBB 4.16.7 may display a nested reply without its parent relationship when the parent is cached as a remote object.
- Deleting an entire Discord community thread does not send an ActivityPub Delete. Message deletion is handled separately.
