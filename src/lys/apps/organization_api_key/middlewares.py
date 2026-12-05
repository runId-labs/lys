"""
Authentication middleware for the organization_api_key app.

Resolves the API key a request carries in its Authorization header and exposes it to the
permission layer as `request.state.organization_api_key_caller`.
"""
import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from lys.apps.organization_api_key.consts import (
    ORGANIZATION_API_KEY_CALLER_STATE_KEY,
    ORGANIZATION_API_KEY_REFUSED_STATE_KEY,
)
from lys.core.consts.requests import RATE_LIMIT_SUBJECT_STATE_KEY
from lys.core.interfaces.middlewares import MiddlewareInterface
from lys.core.utils.manager import AppManagerCallerMixin

logger = logging.getLogger(__name__)

AUTHORIZATION_PREFIX = "Bearer "


class OrganizationApiKeyAuthMiddleware(MiddlewareInterface, BaseHTTPMiddleware, AppManagerCallerMixin):
    """
    Authenticates a request made with an API key: `Authorization: Bearer <secret>`.

    A secret is told from a session token by its prefix, so a session token never costs a
    database lookup here. A key is read only on a request no user is connected on: a
    request never acts as a user and a key at once. A key that resolves to no valid key is
    refused: every webservice answers INVALID_ORGANIZATION_API_KEY (see OrganizationApiKeyPermission).

    Ordering: it reads the connected user resolved by the user authentication middleware,
    and the rate limit reads what it resolves. Starlette runs middlewares in the reverse of
    their declaration, so it is declared after the rate limit and before the user
    authentication middleware.
    """

    def __init__(self, app):
        BaseHTTPMiddleware.__init__(self, app)

    async def dispatch(self, request: Request, call_next):
        caller = None
        refused = False
        secret = self._presented_secret(request)

        if secret is not None and getattr(request.state, "connected_user", None) is None:
            organization_api_key_service = self.app_manager.get_service("organization_api_key")
            async with self.app_manager.database.get_session() as session:
                caller = await organization_api_key_service.resolve_caller(secret, session)
                if caller is not None:
                    await organization_api_key_service.record_use(caller.key_id, session)

            if caller is None:
                # Not raised here: the request still goes through the rate limit, in its IP's
                # anonymous bucket, so trying keys stays throttled. The permission answers
                # INVALID_ORGANIZATION_API_KEY on every webservice. Never log the secret, nor any part of it.
                refused = True
                logger.info("API key refused: unknown, revoked, expired or of a deleted client")
            else:
                # Webservices reading other apps through GraphQL forward the caller's token:
                # forwarding the key keeps those reads within the key's own rights.
                request.state.access_token = secret
                # Counted per key by the rate limit, at the per-user limit.
                setattr(request.state, RATE_LIMIT_SUBJECT_STATE_KEY, f"organization_api_key:{caller.key_id}")
                logger.info("API key %s authenticated for client %s", caller.key_id, caller.client_id)

        setattr(request.state, ORGANIZATION_API_KEY_CALLER_STATE_KEY, caller)
        setattr(request.state, ORGANIZATION_API_KEY_REFUSED_STATE_KEY, refused)
        return await call_next(request)

    def _presented_secret(self, request: Request) -> str | None:
        """The API key secret of the Authorization header, or None when it carries none."""
        header = request.headers.get("Authorization", "")
        if not header.startswith(AUTHORIZATION_PREFIX):
            return None

        token = header[len(AUTHORIZATION_PREFIX):]
        if not token.startswith(self.app_manager.get_service("organization_api_key").secret_prefix()):
            return None
        return token
