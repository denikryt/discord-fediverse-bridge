"""Real command and SQLite subscription world with deterministic network edges."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.commands import subscribe
from src.fedify_gateway_client import FollowCommunityResult
from support.db import add_registered_user, build_database
from support.runtime import build_test_policy_service

GROUP = 'https://lemmy.example/c/hackers'


def build_subscription_world(tmp_path, monkeypatch, tree, interaction):
    """Register a real command whose discovery and prepared Follow use fake transport."""
    database = build_database(tmp_path, 'subscriptions.db')
    add_registered_user(database, discord_user_id=str(interaction.user.id))
    remote = SimpleNamespace(
        resolve_community=AsyncMock(return_value={'id': 777, 'name': 'hackers', 'actor_id': GROUP}),
        close=AsyncMock(),
    )
    monkeypatch.setattr(subscribe, 'LemmyClient', lambda origin: remote)
    gateway = SimpleNamespace(
        prepare_community_follow=AsyncMock(return_value=FollowCommunityResult(
            community_actor_url=GROUP, community_inbox_url=f'{GROUP}/inbox',
            follow_activity_id='https://discord-bridge.example.com/actors/services/bridge/activities/follow/test',
        )),
        send_prepared_community_follow=AsyncMock(),
    )
    subscribe.register(tree, database, gateway,
                       SimpleNamespace(discord_guild_allowlist=[], federation_allowlist=[]),
                       policy_service=build_test_policy_service(database))
    return SimpleNamespace(database=database, gateway=gateway, remote=remote,
                           command=tree.commands['subscribe-community'].callback)
