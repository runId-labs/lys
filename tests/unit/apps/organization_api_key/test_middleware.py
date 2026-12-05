"""
Unit tests for OrganizationApiKeyAuthMiddleware.

Only a secret carrying the key prefix is looked up, only when no user is connected; a valid key
is exposed with its rate limit subject and forwarded token, an invalid one is flagged refused.
"""
import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

from starlette.requests import Request

from lys.apps.organization_api_key.middlewares import OrganizationApiKeyAuthMiddleware
from lys.apps.organization_api_key.modules.organization_api_key.models import OrganizationApiKeyCaller

PREFIX = "lys_"
CALLER = OrganizationApiKeyCaller(key_id="key-1", client_id="client-1", webservices=frozenset(), licensed=True)


def _app_manager():
    service = MagicMock()
    service.secret_prefix.return_value = PREFIX
    service.resolve_caller = AsyncMock(
        side_effect=lambda secret, _session: CALLER if secret == PREFIX + "good" else None
    )
    service.record_use = AsyncMock()

    @asynccontextmanager
    async def get_session():
        yield MagicMock()

    app_manager = MagicMock()
    app_manager.get_service.return_value = service
    app_manager.database.get_session = get_session
    return app_manager, service


def _dispatch(authorization=None, connected_user=None):
    app_manager, service = _app_manager()
    headers = [(b"authorization", authorization.encode())] if authorization else []
    request = Request({"type": "http", "method": "POST", "path": "/graphql", "headers": headers})
    request.state.connected_user = connected_user
    request.state.access_token = None

    async def call_next(req):
        return req.state

    with patch.object(OrganizationApiKeyAuthMiddleware, "app_manager", app_manager):
        state = asyncio.run(OrganizationApiKeyAuthMiddleware(app=MagicMock()).dispatch(request, call_next))
    return state, service


class TestOrganizationApiKeyAuthMiddleware:

    def test_valid_key_is_exposed_counted_and_forwarded(self):
        state, service = _dispatch(f"Bearer {PREFIX}good")
        assert state.organization_api_key_caller == CALLER and state.organization_api_key_refused is False
        assert state.rate_limit_subject == "organization_api_key:key-1"
        assert state.access_token == f"{PREFIX}good"
        service.record_use.assert_awaited_once()

    def test_invalid_key_is_refused_without_being_recorded(self):
        state, service = _dispatch(f"Bearer {PREFIX}bad")
        assert state.organization_api_key_caller is None and state.organization_api_key_refused is True
        assert getattr(state, "rate_limit_subject", None) is None and state.access_token is None
        service.record_use.assert_not_awaited()

    def test_other_credentials_are_not_looked_up(self):
        for header in ("Bearer session-token", f"Service {PREFIX}good", None):
            state, service = _dispatch(header)
            assert state.organization_api_key_caller is None and state.organization_api_key_refused is False
            service.resolve_caller.assert_not_awaited()

    def test_connected_user_wins_and_the_key_is_not_read(self):
        state, service = _dispatch(f"Bearer {PREFIX}good", connected_user={"sub": "user-1"})
        assert state.organization_api_key_caller is None and state.organization_api_key_refused is False
        service.resolve_caller.assert_not_awaited()
