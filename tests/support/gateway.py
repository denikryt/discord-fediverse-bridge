"""Gateway-side fake builders for bridge scenario tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from src.fedify_gateway_client import PublishContentResult
from tests_constants import BRIDGE_HOST_DOMAIN, LEMMY_EXAMPLE_DOMAIN

COMMUNITY_ACTOR_URL = f"https://{LEMMY_EXAMPLE_DOMAIN}/c/hackers"


def build_publish_result(
    *,
    kind: str = "post",
    activity_id: str | None = None,
    object_id: str | None = None,
    community_actor_url: str = COMMUNITY_ACTOR_URL,
) -> PublishContentResult:
    """Build one stable publish result returned by the fake gateway."""
    return PublishContentResult(
        activity_id=activity_id
        or f"https://{BRIDGE_HOST_DOMAIN}/actors/users/alice/activities/create/{kind}/1",
        object_id=object_id
        or f"https://{BRIDGE_HOST_DOMAIN}/actors/users/alice/objects/{kind}/1",
        community_actor_url=community_actor_url,
    )


def build_gateway_mock(
    *,
    publish_kind: str = "post",
    activity_id: str | None = None,
    object_id: str | None = None,
    community_actor_url: str = COMMUNITY_ACTOR_URL,
) -> AsyncMock:
    """Build a gateway mock with a stable `publish_content` return value."""
    gateway = AsyncMock()
    gateway.render_community_create.side_effect = render_community_create
    gateway.publish_content.return_value = build_publish_result(
        kind=publish_kind,
        activity_id=activity_id,
        object_id=object_id,
        community_actor_url=community_actor_url,
    )
    return gateway


async def render_community_create(request: object) -> SimpleNamespace:
    """Return an exact canonical Create from the gateway's render boundary."""
    actor = f"{request.activity_id.split('/actors/')[0]}/actors/users/{request.actor_username}"
    public = "https://www.w3.org/ns/activitystreams#Public"
    group = request.community_actor_url
    object_json = {
        "id": request.object_id,
        "type": "Note" if request.software_profile == "nodebb" or request.kind == "comment" else "Page",
        "attributedTo": actor,
        "audience": group,
        "to": [public, group],
        "published": request.published_at,
        "source": {"content": request.body_markdown, "mediaType": "text/markdown"},
        "inReplyTo": request.in_reply_to_object_id,
    }
    if request.kind == "post":
        object_json["name"] = request.title
    if request.software_profile == "nodebb":
        object_json["context"] = request.conversation_root_object_id
    return SimpleNamespace(
        activity_id=request.activity_id,
        object_id=request.object_id,
        published_at=request.published_at,
        activity_json={
            "id": request.activity_id,
            "type": "Create",
            "actor": actor,
            "to": [public, group],
            "cc": [actor, f"{actor}/followers"],
            "object": object_json,
        },
    )



def canonical_mutation_render(request, result):
    """Supply canonical Group addressing for a fake gateway mutation response.

    Fakes retain their own faults and call counts; successful render responses
    satisfy the same owner, parent and recipient contract as the gateway.
    """
    if not request.render_only:
        return result
    actor = f"{request.activity_id.split('/actors/')[0]}/actors/users/{request.actor_username}"
    group = request.community_actor_url
    public = 'https://www.w3.org/ns/activitystreams#Public'
    deleting = '/activities/delete/' in request.activity_id
    obj = request.ap_object_id if deleting else {
        'id': request.ap_object_id, 'attributedTo': actor,
        'type': 'Note' if request.software_profile == 'nodebb' or request.kind == 'comment' else 'Page',
        'audience': group, 'to': [public, group],
        'inReplyTo': request.in_reply_to_object_id,
        'content': request.body_markdown,
        'context': request.conversation_root_object_id,
    }
    from src.fedify_gateway_client import CanonicalMutationResult
    return CanonicalMutationResult(result.activity_id, result.object_id, {
        'id': result.activity_id, 'type': 'Delete' if deleting else 'Update',
        'actor': actor, 'to': [public, group], 'object': obj,
    })
