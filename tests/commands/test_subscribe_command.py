"""Command parsing, discovery and real subscription lifecycle scenarios."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from support.subscription_runtime import GROUP, build_subscription_world
from src.fedify_gateway_client import FollowNotDispatchedError
from src.commands import subscribe
from src.bridge_policy import BridgePolicyService
from tests_constants import BRIDGE_EXAMPLE_DOMAIN, LEMMY_EXAMPLE_DOMAIN


def _policy_service(database, settings):
    """Build the effective policy dependency used by autocomplete callbacks."""
    return BridgePolicyService(
        settings=settings, repository=database.bridge_policy_entries
    )


@pytest.mark.asyncio
async def test_subscribe_community_success(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    assert follow.follow_dispatch_state == "sent"
    world.gateway.send_prepared_community_follow.assert_awaited_once()


@pytest.mark.asyncio
async def test_subscribe_community_rejects_duplicate_accepted(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    world.database.bridge_actor_follows.accept_verified_follow(
            follow_activity_id=follow.follow_activity_id, actor_id=GROUP)
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    assert world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id).follow_activity_id == binding.follow_activity_id
    world.gateway.send_prepared_community_follow.assert_awaited_once()


@pytest.mark.asyncio
async def test_subscribe_community_rejects_duplicate_pending(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    assert world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id).follow_activity_id == binding.follow_activity_id
    world.gateway.send_prepared_community_follow.assert_awaited_once()


@pytest.mark.asyncio
async def test_subscribe_community_rejects_when_community_resolution_fails(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    world.remote.resolve_community.side_effect = RuntimeError("remote unavailable")
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is None
    assert world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP) is None
    world.gateway.send_prepared_community_follow.assert_not_awaited()


@pytest.mark.asyncio
async def test_subscribe_community_marks_failed_when_follow_dispatch_fails(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    world.gateway.send_prepared_community_follow.side_effect = FollowNotDispatchedError("sender unavailable")
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    assert follow.follow_dispatch_state == "prepared"


@pytest.mark.asyncio
async def test_subscribe_community_retries_failed_subscription(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    world.gateway.send_prepared_community_follow.side_effect = FollowNotDispatchedError("sender unavailable")
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    assert follow.follow_dispatch_state == "prepared"
    world.gateway.send_prepared_community_follow.side_effect = None
    await world.command(interaction, community=GROUP, channel=forum_channel, instance_domain=None)
    retried = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert retried.follow_activity_id == follow.follow_activity_id
    assert retried.follow_dispatch_state == "sent"
    assert world.gateway.send_prepared_community_follow.await_count == 2


# ---------------------------------------------------------------------------
# Helpers for allowlist / instance_domain tests
# ---------------------------------------------------------------------------


def _settings(allowlist: list[str]) -> SimpleNamespace:
    """Build a minimal settings stub with the given federation_allowlist."""
    return SimpleNamespace(
        discord_guild_allowlist=[],
        federation_allowlist=allowlist,
        normalized_public_bridge_base_url="https://bridge.example.com",
    )


def _make_interaction(instance_domain: str | None) -> AsyncMock:
    """Build an interaction stub that carries a namespace.instance_domain value."""
    mock = AsyncMock()
    mock.response.send_message = AsyncMock()
    mock.user.id = "1234567890"
    mock.guild_id = 99999
    mock.namespace = SimpleNamespace(instance_domain=instance_domain)
    return mock


def test_subscribe_command_callback_uses_instance_domain_parameter(
    command_tree, database, fedify_gateway
):
    """The slash-command callback should expose the generic instance parameter name."""
    settings = SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )

    command = command_tree.commands["subscribe-community"]

    assert "instance_domain" in command.callback.__annotations__
    assert "lemmy_instance" not in command.callback.__annotations__


# ---------------------------------------------------------------------------
# Instance autocomplete tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_subscribe_instance_autocomplete_returns_allowlist_entries(
    command_tree, database, fedify_gateway
):
    # When federation_allowlist is non-empty, _instance_autocomplete must return
    # one Choice per entry with value = "https://" + hostname.
    settings = _settings(["lemmy.world", "beehaw.org"])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    autocomplete_fn = subscribe._instance_autocomplete(
        settings, database, _policy_service(database, settings)
    )

    interaction = _make_interaction(None)
    choices = await autocomplete_fn(interaction, "")

    assert [(choice.name, choice.value) for choice in choices] == [
        ("beehaw.org", "https://beehaw.org"),
        ("lemmy.world", "https://lemmy.world"),
        ("bridge.example.com", "https://bridge.example.com"),
    ]


@pytest.mark.asyncio
async def test_subscribe_instance_autocomplete_returns_empty_for_open_federation(
    command_tree, database, fedify_gateway
):
    # When federation_allowlist is empty, _instance_autocomplete must return []
    # so the user types the URL manually.
    settings = _settings([])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    autocomplete_fn = subscribe._instance_autocomplete(
        settings, database, _policy_service(database, settings)
    )

    interaction = _make_interaction(None)
    choices = await autocomplete_fn(interaction, "")

    assert [(choice.name, choice.value) for choice in choices] == [
        ("bridge.example.com", "https://bridge.example.com"),
    ]


# ---------------------------------------------------------------------------
# Community autocomplete + allowlist tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_subscribe_autocomplete_uses_lemmy_instance_url(
    command_tree, database, lemmy, fedify_gateway
):
    # When instance_domain is provided and the allowlist is empty, autocomplete
    # must create a temporary LemmyClient for that URL, query it, and return
    # its communities.
    remote_instance_url = "https://lemmy.world"
    interaction = _make_interaction(remote_instance_url)
    remote_communities = [
        {
            "community": {
                "name": "worldnews",
                "title": "World News",
                "actor_id": f"{remote_instance_url}/c/worldnews",
                "id": 42,
            }
        }
    ]

    settings = _settings([])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    autocomplete_fn = subscribe._community_autocomplete(
        settings, database, _policy_service(database, settings)
    )

    with patch("src.commands.subscribe.LemmyClient") as MockLemmyClient:
        fake_remote = AsyncMock()
        fake_remote.list_communities.return_value = remote_communities
        MockLemmyClient.return_value = fake_remote

        choices = await autocomplete_fn(interaction, "world")

    MockLemmyClient.assert_called_once_with(remote_instance_url)
    fake_remote.list_communities.assert_awaited_once_with(limit=50, type_="Local")
    fake_remote.close.assert_awaited_once()

    assert len(choices) == 1
    assert choices[0].name == "World News (worldnews@lemmy.world)"
    assert choices[0].value == f"lemmy:{remote_instance_url}/c/worldnews|worldnews|42"


@pytest.mark.asyncio
async def test_subscribe_autocomplete_reads_instance_domain_from_raw_payload_when_namespace_omits_it(
    command_tree, database, lemmy, fedify_gateway
):
    """Community autocomplete should stay instance-scoped after clearing focused text."""
    remote_instance_url = "https://lemmy.world"
    interaction = _make_interaction(None)
    interaction.data = {
        "options": [
            {"name": "instance_domain", "value": "lemmy.world"},
            {"name": "community", "value": "", "focused": True},
        ]
    }
    remote_communities = [
        {
            "community": {
                "name": "worldnews",
                "title": "World News",
                "actor_id": f"{remote_instance_url}/c/worldnews",
                "id": 42,
            },
            "counts": {"users_active_month": 456},
        }
    ]

    settings = _settings([])
    autocomplete_fn = subscribe._community_autocomplete(
        settings, database, _policy_service(database, settings)
    )

    with patch("src.commands.subscribe.LemmyClient") as MockLemmyClient:
        fake_remote = AsyncMock()
        fake_remote.list_communities.return_value = remote_communities
        MockLemmyClient.return_value = fake_remote

        choices = await autocomplete_fn(interaction, "")

    MockLemmyClient.assert_called_once_with(remote_instance_url)
    assert choices[0].name == "World News (worldnews@lemmy.world · 456 active/mo)"
    assert choices[0].value == f"lemmy:{remote_instance_url}/c/worldnews|worldnews|42"


@pytest.mark.asyncio
async def test_subscribe_autocomplete_returns_empty_when_global_cache_is_empty(
    command_tree, database, fedify_gateway
):
    # When instance_domain is absent, autocomplete now uses the global
    # Lemmyverse cache. A cold/failed cache still degrades to empty choices
    # without querying a per-instance Lemmy client.
    class EmptyCache:
        """Cache fake representing a cold failed Lemmyverse refresh."""

        async def get_entries(self):
            """Return no cached global discovery entries."""
            return []

    interaction = _make_interaction(None)

    settings = _settings([])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    autocomplete_fn = subscribe._community_autocomplete(
        settings,
        database,
        _policy_service(database, settings),
        lemmyverse_cache=EmptyCache(),
    )

    with patch("src.commands.subscribe.LemmyClient") as MockLemmyClient:
        choices = await autocomplete_fn(interaction, "")

    MockLemmyClient.assert_not_called()
    assert choices == []


@pytest.mark.asyncio
async def test_subscribe_autocomplete_rejects_unlisted_instance(
    command_tree, database, fedify_gateway
):
    # When the allowlist is non-empty and instance_domain is not in it,
    # autocomplete must return an empty list without querying Lemmy.
    interaction = _make_interaction("https://forbidden.instance")

    settings = _settings(["allowed.example"])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    autocomplete_fn = subscribe._community_autocomplete(
        settings, database, _policy_service(database, settings)
    )

    with patch("src.commands.subscribe.LemmyClient") as MockLemmyClient:
        choices = await autocomplete_fn(interaction, "")

    MockLemmyClient.assert_not_called()
    assert choices == []


@pytest.mark.asyncio
async def test_subscribe_community_rejects_unlisted_lemmy_instance(
    command_tree, interaction, forum_channel, database, lemmy, fedify_gateway
):
    # When instance_domain is not in the allowlist, the command handler must
    # return an ephemeral error before touching the DB or Lemmy.
    settings = _settings(["allowed.example"])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )

    command = command_tree.commands["subscribe-community"]
    await command.callback(
        interaction,
        community=f"https://{LEMMY_EXAMPLE_DOMAIN}/c/hackers|hackers|777",
        channel=forum_channel,
        instance_domain="https://forbidden.instance",
    )

    database.remote_subscriptions.create_subscription.assert_not_called()
    interaction.response.send_message.assert_awaited_once_with(
        "Instance **forbidden.instance** is not in the federation allowlist.",
        ephemeral=True,
    )


@pytest.mark.asyncio
async def test_subscribe_global_autocomplete_uses_lemmyverse_without_instance(
    command_tree, database, fedify_gateway
):
    """No-instance community autocomplete should use cached Lemmyverse actor URLs."""
    from src.lemmyverse_communities import LemmyverseCommunityEntry

    class FakeCache:
        """Small cache fake exposing the get_entries contract used by autocomplete."""

        async def get_entries(self):
            """Return one global Lemmyverse entry without network access."""
            return [
                LemmyverseCommunityEntry(
                    name="technology",
                    title="Technology",
                    actor_id="https://lemmy.world/c/technology",
                    host="lemmy.world",
                    handle="!technology@lemmy.world",
                    active_users_month=123,
                    search_text="technology\ntechnology@lemmy.world\n!technology@lemmy.world\nlemmy.world",
                    feed_order=0,
                )
            ]

    interaction = _make_interaction(None)
    settings = _settings([])
    autocomplete_fn = subscribe._community_autocomplete(
        settings,
        database,
        _policy_service(database, settings),
        lemmyverse_cache=FakeCache(),
    )

    with patch("src.commands.subscribe.LemmyClient") as MockLemmyClient:
        with patch(
            "src.commands.subscribe.fetch_bridge_community_summaries", new=AsyncMock()
        ) as fetch_mock:
            choices = await autocomplete_fn(interaction, "tech")

    MockLemmyClient.assert_not_called()
    fetch_mock.assert_not_awaited()
    assert len(choices) == 1
    assert choices[0].name == "Technology (technology@lemmy.world · 123 active/mo)"
    assert choices[0].value == "https://lemmy.world/c/technology"


@pytest.mark.asyncio
async def test_subscribe_global_autocomplete_filters_allowlist(
    command_tree, database, fedify_gateway
):
    """Global autocomplete should hide Lemmyverse communities from blocked hosts."""
    from src.lemmyverse_communities import LemmyverseCommunityEntry

    class FakeCache:
        """Cache fake with allowed and forbidden hosts for policy filtering."""

        async def get_entries(self):
            """Return entries from two hosts so allowlist filtering is observable."""
            return [
                LemmyverseCommunityEntry(
                    "news",
                    "News",
                    "https://allowed.example/c/news",
                    "allowed.example",
                    "!news@allowed.example",
                    None,
                    "news allowed.example",
                    0,
                ),
                LemmyverseCommunityEntry(
                    "news",
                    "News",
                    "https://blocked.example/c/news",
                    "blocked.example",
                    "!news@blocked.example",
                    None,
                    "news blocked.example",
                    1,
                ),
            ]

    interaction = _make_interaction(None)
    settings = _settings(["allowed.example"])
    autocomplete_fn = subscribe._community_autocomplete(
        settings,
        database,
        _policy_service(database, settings),
        lemmyverse_cache=FakeCache(),
    )

    choices = await autocomplete_fn(interaction, "news")

    assert [choice.value for choice in choices] == ["https://allowed.example/c/news"]


@pytest.mark.asyncio
async def test_subscribe_community_rejects_plain_name_without_instance(
    command_tree, interaction, forum_channel, database, fedify_gateway
):
    """Plain community names are ambiguous when no instance_domain is provided."""
    settings = _settings([])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )

    command = command_tree.commands["subscribe-community"]
    await command.callback(interaction, community="technology", channel=forum_channel)

    database.remote_subscriptions.create_subscription.assert_not_called()
    interaction.response.send_message.assert_awaited_once_with(
        "Select a community from autocomplete, paste a full community URL, use !name@instance, or provide instance_domain.",
        ephemeral=True,
    )


@pytest.mark.asyncio
async def test_subscribe_community_rejects_forbidden_actor_url_without_instance(
    command_tree, interaction, forum_channel, database, fedify_gateway
):
    """Submit must re-check allowlist even for manually supplied actor URLs."""
    settings = _settings(["allowed.example"])
    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )

    command = command_tree.commands["subscribe-community"]
    await command.callback(
        interaction, community="https://blocked.example/c/news", channel=forum_channel
    )

    database.remote_subscriptions.create_subscription.assert_not_called()
    fedify_gateway.follow_community.assert_not_awaited()
    interaction.response.send_message.assert_awaited_once_with(
        "Instance **blocked.example** is not in the federation allowlist.",
        ephemeral=True,
    )


@pytest.mark.asyncio
async def test_subscribe_community_accepts_actor_url_without_instance(tmp_path, monkeypatch, command_tree, interaction, forum_channel):
    """Run the real command and observe durable Follow and channel state."""
    world = build_subscription_world(tmp_path, monkeypatch, command_tree, interaction)
    await world.command(interaction, community=GROUP, channel=forum_channel,
                        instance_domain=None)
    binding = world.database.remote_subscriptions.get_subscription_by_channel(forum_channel.id)
    assert binding is not None
    follow = world.database.bridge_actor_follows.get_bridge_actor_follow(GROUP)
    assert binding.follow_activity_id == follow.follow_activity_id
    assert binding.status == "pending"
    assert follow.follow_dispatch_state == "sent"
    world.gateway.send_prepared_community_follow.assert_awaited_once()


def test_subscribe_community_channel_description_fits_discord_limit(
    command_tree, database, fedify_gateway
) -> None:
    """Slash option descriptions must satisfy Discord's 100 character limit."""
    settings = SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[])

    subscribe.register(
        command_tree,
        database,
        fedify_gateway,
        settings,
        _policy_service(database, settings),
    )
    command = command_tree.commands["subscribe-community"]
    descriptions = getattr(
        command.callback, "__discord_app_commands_param_description__"
    )

    assert 1 <= len(descriptions["channel"]) <= 100
    assert "leave empty" in descriptions["channel"]

@pytest.mark.asyncio
async def test_bridge_autocomplete_uses_nested_raw_instance_domain_for_actor_url_search(
    database, caplog
) -> None:
    """A Discord raw subcommand option identifies the same permitted remote Bridge."""
    from src.community_discovery import BridgeCommunitySummary

    settings = _settings(["remote.bridge.test"])
    policy = _policy_service(database, settings)
    interaction = _make_interaction(None)
    interaction.data = {
        "options": [{"name": "lookup", "options": [
            {"name": "instance_domain", "value": "remote.bridge.test"},
            {"name": "community", "value": "/c/science", "focused": True},
        ]}],
    }
    summary = BridgeCommunitySummary(
        id=87, slug="science", name="science", title="Science", description=None,
        actor_id="https://remote.bridge.test/communities/science",
        alternate_actor_id="https://remote.bridge.test/c/science",
        handle="!science@remote.bridge.test",
    )
    with patch("src.commands.subscribe.fetch_bridge_community_summaries", new=AsyncMock(return_value=[summary])) as bridge_fetch:
        with patch("src.commands.subscribe.LemmyClient") as lemmy_mock:
            choices = await subscribe._community_autocomplete(settings, database, policy)(
                interaction, "/c/science"
            )
    bridge_fetch.assert_awaited_once_with("https://remote.bridge.test")
    lemmy_mock.assert_not_called()
    assert len(choices) == 1
    assert choices[0].value.startswith("bridge-remote:")
    assert "|87" not in choices[0].value


@pytest.mark.asyncio
async def test_blocked_bridge_autocomplete_logs_denied_origin_before_any_network(
    database, caplog
) -> None:
    """Blocked remote origin is denied before Bridge discovery or Lemmy fallback."""
    import logging

    settings = _settings(["allowed.bridge.test"])
    policy = _policy_service(database, settings)
    interaction = _make_interaction("denied.bridge.test")
    caplog.set_level(logging.INFO, logger="src.commands.subscribe")
    with patch("src.commands.subscribe.fetch_bridge_community_summaries", new=AsyncMock()) as bridge_fetch:
        with patch("src.commands.subscribe.LemmyClient") as lemmy_mock:
            choices = await subscribe._community_autocomplete(settings, database, policy)(interaction, "")
    assert choices == []
    bridge_fetch.assert_not_awaited()
    lemmy_mock.assert_not_called()
    assert "origin=https://denied.bridge.test reason=denied_origin" in caplog.text
