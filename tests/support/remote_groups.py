"""Prepare canonical remote Group objects with verified original ownership."""
from src.activitypub_models import ActivityPubObject

OWNER = 'https://lemmy.example/u/bob'


def create_remote_root(database, **values):
    """Prepare a retained remote Create before testing its later mutations."""
    snapshot = ActivityPubObject(
        ap_id=values['ap_object_id'], kind='post', title='Original title',
        body_markdown='Original body', published_at='2026-01-01T00:00:00Z',
        author_name='bob', attributed_to_actor_id=OWNER,
    ).model_dump(mode='json')
    return database.discord_fanout_groups.get_or_create_remote_thread_group(
        community_actor_id=values['community_actor_id'], ap_object_id=values['ap_object_id'],
        ap_activity_id=values.get('ap_activity_id') or f"{values['ap_object_id']}/create",
        source_owner_actor_id=OWNER, first_object_json=snapshot,
    )


def create_remote_reply(database, **values):
    """Prepare a retained remote reply owned by the same authenticated author."""
    root = database.discord_fanout_groups.get_thread_group_by_id(values['thread_group_id'])
    snapshot = ActivityPubObject(
        ap_id=values['ap_object_id'], kind='comment', post_ap_id=root.ap_object_id,
        body_markdown='Original body', published_at='2026-01-01T00:00:00Z',
        author_name='bob', attributed_to_actor_id=OWNER,
    ).model_dump(mode='json')
    return database.discord_fanout_groups.get_or_create_remote_message_group(
        community_actor_id=values['community_actor_id'], ap_object_id=values['ap_object_id'],
        ap_activity_id=values.get('ap_activity_id') or f"{values['ap_object_id']}/create",
        source_owner_actor_id=OWNER, thread_group_id=values['thread_group_id'], parent_message_group_id=None,
        first_object_json=snapshot,
    )
