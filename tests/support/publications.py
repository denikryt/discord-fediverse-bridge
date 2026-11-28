"""Prepare canonical publications and original recipient proof for mutation tests."""
from datetime import datetime, timezone
from sqlalchemy import select
from src.models import UserActorOutboundDelivery, UserActorOutboundSource

from src.content_sync.persistence import persist_publish_artifacts
from support.db import add_accepted_subscription


def create_remote_publication(database, **values):
    """Persist the same immutable Create evidence as a successful remote publication.

    Mutation scenarios start after Create commit. Keeping the original Group
    recipient here prevents each scenario from inventing incomplete DB rows.
    """
    group = values.get('community_actor_url')
    if group is None or database.local_communities.get_local_community_by_actor_url(group) is not None:
        return database.activitypub_objects.create_published_activity_object(**values)
    actor = values['actor_url']
    group = values['community_actor_url']
    public = 'https://www.w3.org/ns/activitystreams#Public'
    channel = values.get('discord_channel_id') or 10
    message = values.get('discord_message_id') or 11
    guild = values.get('discord_guild_id') or 1
    parent = values.get('in_reply_to_object_id')
    root = values.get('conversation_root_object_id') or values['object_id']
    published = values.get('published_at') or datetime(2026, 1, 1, tzinfo=timezone.utc)
    activity = {
        'id': values['activity_id'], 'type': 'Create', 'actor': actor,
        'to': [public, group], 'cc': [actor, f'{actor}/followers'],
        'object': {'id': values['object_id'], 'type': 'Page' if values['kind'] == 'post' else 'Note',
                   'attributedTo': actor, 'audience': group, 'inReplyTo': parent,
                   'source': {'content': values['body_markdown'], 'mediaType': 'text/markdown'}},
    }
    if database.remote_subscriptions.get_subscription_by_channel(channel) is None:
        add_accepted_subscription(database, channel_id=channel, guild_id=guild, community_actor_url=group)
    follow = database.bridge_actor_follows.get_bridge_actor_follow(group)
    persist_publish_artifacts(
        database, source_id=str(message), actor_username=values['actor_username'],
        actor_url=actor, community_actor_url=group, activity_id=values['activity_id'],
        object_id=values['object_id'], activity_json=activity, kind=values['kind'],
        title=values.get('title'), body_markdown=values['body_markdown'],
        in_reply_to_object_id=parent, conversation_root_object_id=root,
        discord_channel_id=channel, discord_message_id=message,
        discord_guild_id=guild, published_at=published,
        direct_group_recipients=[{
            'actorId': group, 'inboxUrl': f'{group}/inbox',
            'followActivityId': follow.follow_activity_id,
            'discordChannelId': channel, 'discordGuildId': guild,
            'softwareProfile': 'threadiverse',
        }],
    )
    # Mutation scenarios begin after successful Create delivery, including its ACK.
    with database.immediate_session() as session:
        source = session.scalar(select(UserActorOutboundSource).where(
            UserActorOutboundSource.activity_id == values['activity_id']))
        for delivery in session.scalars(select(UserActorOutboundDelivery).where(
            UserActorOutboundDelivery.source_id == source.id)):
            delivery.status = 'delivered'
            delivery.delivered_at = published
    return database.activitypub_objects.get_published_activity_object_by_object_id(values['object_id'])
