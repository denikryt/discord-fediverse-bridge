"""Command rejection and durable destination removal scenarios."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.commands import unsubscribe
from src.bridge_policy import BridgePolicyService
from tests_constants import LEMMY_EXAMPLE_DOMAIN


def _policy_service(database, settings):
    """Build the explicit policy dependency used by production composition."""
    return BridgePolicyService(
        settings=settings, repository=database.bridge_policy_entries
    )


@pytest.mark.asyncio
async def test_unsubscribe_channel_success(tmp_path, command_tree, interaction, forum_channel, fedify_gateway):
    """Removing one of two destinations retains the shared accepted Follow."""
    from support.db import build_database, add_accepted_subscription, add_registered_user
    database = build_database(tmp_path, 'unsubscribe.db')
    add_registered_user(database, discord_user_id=str(interaction.user.id))
    actor = f"https://{LEMMY_EXAMPLE_DOMAIN}/c/hackers"
    add_accepted_subscription(database, channel_id=forum_channel.id, guild_id=interaction.guild_id)
    add_accepted_subscription(database, channel_id=54321, guild_id=interaction.guild_id)
    settings = SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[])
    unsubscribe.register(command_tree, database, fedify_gateway, settings,
                         _policy_service(database, settings))
    await command_tree.commands['unsubscribe-channel'].callback(interaction, forum_channel)
    assert database.remote_subscriptions.get_subscription_by_channel(forum_channel.id) is None
    assert database.remote_subscriptions.get_subscription_by_channel(54321) is not None
    assert database.bridge_actor_follows.get_bridge_actor_follow(actor).cancel_requested is False
    fedify_gateway.unfollow_community.assert_not_awaited()
    assert 'unsubscribed' in interaction.response.send_message.await_args.args[0]


@pytest.mark.asyncio
async def test_unsubscribe_channel_rejects_missing_subscription(
    command_tree, interaction, forum_channel, database, fedify_gateway
):
    # Missing mappings are reported ephemerally and must not trigger a delete call.
    database.remote_subscriptions.get_subscription_by_channel.return_value = None
    database.local_subscribers.get_local_subscriber_by_channel.return_value = None

    settings = SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[])

    unsubscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )

    command = command_tree.commands["unsubscribe-channel"]
    await command.callback(interaction, forum_channel)

    database.remote_subscriptions.delete_subscription.assert_not_called()
    interaction.response.send_message.assert_awaited_once_with(
        "Channel <#12345> has no active subscription.",
        ephemeral=True,
    )
