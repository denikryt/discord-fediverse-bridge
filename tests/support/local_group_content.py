"""Prepare confirmed local Group host surfaces through repository reservations."""


def create_delivered_host_root(database, *, owner="https://lemmy.example/u/bob", **values):
    """Prepare a verified Create after Discord accepted the unique host send."""
    repository = database.local_community_content
    reserved = repository.reserve_inbound_thread(
        local_community_id=values['local_community_id'],
        ap_activity_id=values['ap_activity_id'], ap_object_id=values['ap_object_id'],
        source_owner_actor_id=owner, origin_subscriber_actor_id=owner,
        inbound_create_snapshot={'title': 'Remote topic', 'content': 'Remote body'},
    )
    repository.finish_inbound_host_attempt(
        canonical_id=reserved.canonical.id, attempt_id=reserved.attempt_id, kind='post',
        state='delivered', discord_thread_id=values['discord_thread_id'],
        discord_message_id=values['discord_starter_message_id'],
    )
    return reserved.canonical


def create_delivered_host_parent(database, root, object_id, message_id):
    """Prepare the mapped remote parent required before accepting a nested reply."""
    repository = database.local_community_content
    owner = root.source_owner_actor_id
    reserved = repository.reserve_inbound_message(
        local_community_id=root.local_community_id, local_community_thread_id=root.id,
        ap_activity_id=f'{object_id}/create', ap_object_id=object_id,
        parent_ap_object_id=root.ap_object_id,
        source_owner_actor_id=owner, origin_subscriber_actor_id=owner,
        inbound_create_snapshot={'content': 'Original parent'},
    )
    repository.finish_inbound_host_attempt(
        canonical_id=reserved.canonical.id, attempt_id=reserved.attempt_id,
        kind='comment', state='delivered', discord_message_id=message_id,
    )
