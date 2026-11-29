"""Behavior scenarios for community subscription lifecycle decisions."""

from __future__ import annotations
from support.runtime import build_test_policy_service

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.activitypub_handlers import dispatch_activitypub_event
from src.activitypub_models import FollowLifecycleEvent
from support.subscription_runtime import GROUP, build_subscription_world
from support.db import add_accepted_subscription
from src.commands import subscribe, unsubscribe
from sqlalchemy import select
from src.models import BridgeActorFollow
from src.db import Database
from tests_constants import BRIDGE_EXAMPLE_DOMAIN, LEMMY_EXAMPLE_DOMAIN


def _database(tmp_path: Path) -> Database:
    """Create one real SQLite repository for subscription behavior scenarios."""
    database = Database(f"sqlite:///{tmp_path / 'behavior-subscriptions.db'}")
    database.migrate()
    return database


def _community_actor_url() -> str:
    """Return the shared fake community actor used across subscription tests."""
    return f"https://{LEMMY_EXAMPLE_DOMAIN}/c/hackers"


def _register_user(database: Database, discord_user_id: str = "1234567890") -> None:
    """Create the minimum registered user required by subscribe-community."""
    database.users.create_user(
        discord_user_id=discord_user_id,
        activitypub_username="alice",
        actor_url=f"https://{BRIDGE_EXAMPLE_DOMAIN}/actors/users/alice",
        inbox_url=f"https://{BRIDGE_EXAMPLE_DOMAIN}/actors/users/alice/inbox",
        outbox_url=f"https://{BRIDGE_EXAMPLE_DOMAIN}/actors/users/alice/outbox",
        followers_url=f"https://{BRIDGE_EXAMPLE_DOMAIN}/actors/users/alice/followers",
        public_key_pem="public-key",
        private_key_pem="private-key",
    )


@pytest.mark.asyncio
async def test_no_subscription_subscribe_command_sends_follow_and_marks_pending(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Execute a subscription command and observe one durable Follow generation."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    first = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert first is not None
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding.follow_activity_id == first.follow_activity_id
    world.gateway.send_prepared_community_follow.assert_awaited_once()
    assert first.follow_dispatch_state == "sent"


@pytest.mark.asyncio
async def test_second_channel_reuses_existing_accepted_bridge_follow(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Execute a subscription command and observe one durable Follow generation."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    first = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert first is not None
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding.follow_activity_id == first.follow_activity_id
    assert world.database.bridge_actor_follows.accept_verified_follow(
        follow_activity_id=first.follow_activity_id, actor_id=GROUP)
    channel = SimpleNamespace(id=54321, name="second", mention="<#54321>")
    await world.command(interaction, community=GROUP, channel=channel, instance_domain=None)
    second = world.database.remote_subscriptions.get_subscription_by_channel(channel.id)
    assert second.follow_activity_id == first.follow_activity_id
    assert second.status == "accepted"
    world.gateway.send_prepared_community_follow.assert_awaited_once()
    assert first.follow_dispatch_state == "sent"


@pytest.mark.asyncio
async def test_pending_subscription_second_subscribe_does_not_send_follow(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Execute a subscription command and observe one durable Follow generation."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    first = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert first is not None
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding.follow_activity_id == first.follow_activity_id
    channel = forum_channel
    await world.command(interaction, community=GROUP, channel=channel, instance_domain=None)
    second = world.database.remote_subscriptions.get_subscription_by_channel(channel.id)
    assert second.follow_activity_id == first.follow_activity_id
    assert second.status == "pending"
    world.gateway.send_prepared_community_follow.assert_awaited_once()
    assert first.follow_dispatch_state == "sent"


@pytest.mark.asyncio
async def test_accepted_subscription_second_subscribe_does_not_send_follow(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Execute a subscription command and observe one durable Follow generation."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    first = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert first is not None
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding.follow_activity_id == first.follow_activity_id
    assert world.database.bridge_actor_follows.accept_verified_follow(
        follow_activity_id=first.follow_activity_id, actor_id=GROUP)
    channel = forum_channel
    await world.command(interaction, community=GROUP, channel=channel, instance_domain=None)
    second = world.database.remote_subscriptions.get_subscription_by_channel(channel.id)
    assert second.follow_activity_id == first.follow_activity_id
    assert second.status == "accepted"
    world.gateway.send_prepared_community_follow.assert_awaited_once()
    assert first.follow_dispatch_state == "sent"


@pytest.mark.asyncio
async def test_follow_dispatch_response_loss_retains_original_sending_generation(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Execute a subscription command and observe one durable Follow generation."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    world.gateway.send_prepared_community_follow.side_effect = RuntimeError("response lost")
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    first = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert first is not None
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding.follow_activity_id == first.follow_activity_id
    world.gateway.send_prepared_community_follow.assert_awaited_once()
    assert first.follow_dispatch_state == "sending"
    assert binding.status == "pending"


@pytest.mark.asyncio
async def test_follow_accepted_event_promotes_all_pending_subscriptions(
    tmp_path: Path,
) -> None:
    """A matching Accept(Follow) should activate ALL pending channel subscriptions."""
    database = _database(tmp_path)
    follow_activity_id = f"https://{BRIDGE_EXAMPLE_DOMAIN}/activities/follow/1"
    community_actor_url = _community_actor_url()
    # Two channels both waiting for acceptance on the same community.
    database.bridge_actor_follows.create_bridge_actor_follow(
        community_actor_id=community_actor_url,
        follow_activity_id=follow_activity_id,
        community_inbox_url=f"{community_actor_url}/inbox",
        status="pending",
    )
    with database.immediate_session() as session:
        saved = session.scalar(select(BridgeActorFollow))
        saved.follow_dispatch_state = "sent"
        saved.remote_software_profile = "threadiverse"
    database.remote_subscriptions.create_subscription(
        discord_channel_id=12345,
        lemmy_community_actor_id=community_actor_url,
        lemmy_community_name="hackers",
        lemmy_community_id=777,
        community_handle=f"!hackers@{LEMMY_EXAMPLE_DOMAIN}",
        community_inbox_url=f"{community_actor_url}/inbox",
        follow_activity_id=follow_activity_id,
        initiated_by_discord_user_id="1111",
        status="pending",
    )
    database.remote_subscriptions.create_subscription(
        discord_channel_id=99999,
        lemmy_community_actor_id=community_actor_url,
        lemmy_community_name="hackers",
        lemmy_community_id=777,
        community_handle=f"!hackers@{LEMMY_EXAMPLE_DOMAIN}",
        community_inbox_url=f"{community_actor_url}/inbox",
        follow_activity_id=follow_activity_id,
        initiated_by_discord_user_id="2222",
        status="pending",
    )
    dm_user = SimpleNamespace(send=AsyncMock())
    runtime = SimpleNamespace(
        database=database,
        bot=SimpleNamespace(
            fetch_user=AsyncMock(return_value=dm_user),
        ),
        bridge_policy_service=build_test_policy_service(database),
    )
    event = FollowLifecycleEvent(
        event_type="follow.accepted",
        delivery_id=f"https://{LEMMY_EXAMPLE_DOMAIN}/activities/accept/1",
        occurred_at=datetime.now(UTC),
        community_actor_id=community_actor_url,
        actor_id=community_actor_url,
        object={"follow_activity_id": follow_activity_id},
    )

    result = await dispatch_activitypub_event(event, runtime)

    assert result.status == "processed"
    # Both channel subscriptions must be accepted.
    sub1 = database.remote_subscriptions.get_subscription_by_channel(12345)
    sub2 = database.remote_subscriptions.get_subscription_by_channel(99999)
    assert sub1.status == "accepted"
    assert sub2.status == "accepted"
    # The bridge-actor follow row must be accepted.
    bridge_follow = database.bridge_actor_follows.get_bridge_actor_follow(
        community_actor_url
    )
    assert bridge_follow.status == "accepted"
    # Both initiating users should receive a DM.
    assert runtime.bot.fetch_user.await_count == 2
    assert dm_user.send.await_count == 2


@pytest.mark.asyncio
async def test_unsubscribe_last_channel_sends_undo_follow(
    tmp_path: Path,
    command_tree,
    interaction,
    forum_channel,
    fedify_gateway,
) -> None:
    """Unsubscribing the last channel for a community sends Undo(Follow)."""
    database = _database(tmp_path)
    _register_user(database)
    community_actor_url = _community_actor_url()
    follow_activity_id = f"https://{BRIDGE_EXAMPLE_DOMAIN}/activities/follow/1"
    database.bridge_actor_follows.create_bridge_actor_follow(
        community_actor_id=community_actor_url,
        follow_activity_id=follow_activity_id,
        community_inbox_url=f"{community_actor_url}/inbox",
        status="accepted",
    )
    with database.immediate_session() as session:
        saved = session.scalar(select(BridgeActorFollow))
        saved.follow_dispatch_state = "sent"
        saved.remote_software_profile = "threadiverse"
    database.remote_subscriptions.create_subscription(
        discord_channel_id=forum_channel.id,
        lemmy_community_actor_id=community_actor_url,
        lemmy_community_name="hackers",
        lemmy_community_id=777,
        community_handle=f"!hackers@{LEMMY_EXAMPLE_DOMAIN}",
        community_inbox_url=f"{community_actor_url}/inbox",
        follow_activity_id=follow_activity_id,
        initiated_by_discord_user_id="1234567890",
        status="accepted",
    )

    unsubscribe.register(
        command_tree,
        database,
        fedify_gateway,
        SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[]),
        policy_service=build_test_policy_service(database),
    )

    command = command_tree.commands["unsubscribe-channel"]
    await command.callback(interaction, forum_channel)

    # Channel subscription must be gone.
    assert (
        database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
        is None
    )
    # Undo(Follow) must be dispatched.
    fedify_gateway.unfollow_community.assert_awaited_once_with(
        community_actor_url, follow_activity_id,
        original_inbox_url=f"{community_actor_url}/inbox",
    )
    # Bridge follow row must be cleaned up.
    assert (
        database.bridge_actor_follows.get_bridge_actor_follow(community_actor_url)
        is None
    )


@pytest.mark.asyncio
async def test_unsubscribe_one_of_two_channels_keeps_bridge_follow(
    tmp_path: Path,
    command_tree,
    interaction,
    forum_channel,
    fedify_gateway,
) -> None:
    """Unsubscribing one of two channels keeps the bridge follow row intact."""
    database = _database(tmp_path)
    _register_user(database)
    community_actor_url = _community_actor_url()
    follow_activity_id = f"https://{BRIDGE_EXAMPLE_DOMAIN}/activities/follow/1"
    database.bridge_actor_follows.create_bridge_actor_follow(
        community_actor_id=community_actor_url,
        follow_activity_id=follow_activity_id,
        community_inbox_url=f"{community_actor_url}/inbox",
        status="accepted",
    )
    with database.immediate_session() as session:
        saved = session.scalar(select(BridgeActorFollow))
        saved.follow_dispatch_state = "sent"
        saved.remote_software_profile = "threadiverse"
    # Two channels subscribed to the same community.
    database.remote_subscriptions.create_subscription(
        discord_channel_id=forum_channel.id,
        lemmy_community_actor_id=community_actor_url,
        lemmy_community_name="hackers",
        lemmy_community_id=777,
        community_handle=f"!hackers@{LEMMY_EXAMPLE_DOMAIN}",
        community_inbox_url=f"{community_actor_url}/inbox",
        follow_activity_id=follow_activity_id,
        initiated_by_discord_user_id="1234567890",
        status="accepted",
    )
    database.remote_subscriptions.create_subscription(
        discord_channel_id=99999,
        lemmy_community_actor_id=community_actor_url,
        lemmy_community_name="hackers",
        lemmy_community_id=777,
        community_handle=f"!hackers@{LEMMY_EXAMPLE_DOMAIN}",
        community_inbox_url=f"{community_actor_url}/inbox",
        follow_activity_id=follow_activity_id,
        initiated_by_discord_user_id="9999",
        status="accepted",
    )

    unsubscribe.register(
        command_tree,
        database,
        fedify_gateway,
        SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[]),
        policy_service=build_test_policy_service(database),
    )

    command = command_tree.commands["unsubscribe-channel"]
    await command.callback(interaction, forum_channel)

    # Only the target channel subscription is removed.
    assert (
        database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
        is None
    )
    assert database.remote_subscriptions.get_subscription_by_channel(99999) is not None
    # No Undo dispatched — the other channel still subscribes.
    fedify_gateway.unfollow_community.assert_not_awaited()
    # Bridge follow row is preserved.
    assert (
        database.bridge_actor_follows.get_bridge_actor_follow(community_actor_url)
        is not None
    )
