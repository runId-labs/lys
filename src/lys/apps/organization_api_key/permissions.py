"""
Permission for requests authenticated with an API key.
"""
from typing import Dict, Optional, Tuple, Type

from sqlalchemy import BinaryExpression, Select

from lys.apps.organization_api_key.consts import (
    ORGANIZATION_API_KEY_ACCESS_LEVEL,
    ORGANIZATION_API_KEY_CALLER_STATE_KEY,
    ORGANIZATION_API_KEY_REFUSED_STATE_KEY,
)
from lys.apps.organization_api_key.errors import INVALID_ORGANIZATION_API_KEY_ERROR
from lys.apps.organization_api_key.modules.organization_api_key.models import OrganizationApiKeyCaller
from lys.core.consts.permissions import ORGANIZATION_ROLE_ACCESS_KEY
from lys.core.contexts import Context
from lys.core.interfaces.entities import EntityInterface
from lys.core.interfaces.permissions import PermissionInterface


class OrganizationApiKeyPermission(PermissionInterface):
    """
    Grants a key the webservices it may call, scoped to its client.

    A webservice is granted when all of these hold:
    - the request authenticated with a key (`OrganizationApiKeyAuthMiddleware`) and no user is connected
    - the webservice declares the ORGANIZATION_API_KEY access level
    - one of the key's roles grants it
    - it is not licensed, or the key's client holds a licence

    The access type is the one of a member of the client, `{"organization_role":
    {"client": [client_id]}}`: the organization permission filters the rows and the
    entities check the objects as they do for a member, so a key reaches its client's
    data and nothing else.
    """

    @classmethod
    async def check_webservice_permission(cls, webservice_id: str,
                                          context: Context) -> tuple[bool | Dict | None, str | None]:
        if context.connected_user is not None:
            return None, None
        if context.get_from_request_state(ORGANIZATION_API_KEY_REFUSED_STATE_KEY, False):
            return None, INVALID_ORGANIZATION_API_KEY_ERROR

        caller: OrganizationApiKeyCaller | None = context.get_from_request_state(ORGANIZATION_API_KEY_CALLER_STATE_KEY)
        if caller is None:
            return None, None

        attributes = context.app_manager.registry.webservices.get(webservice_id, {}).get("attributes", {})
        if ORGANIZATION_API_KEY_ACCESS_LEVEL not in attributes.get("access_levels", []):
            return None, None
        if webservice_id not in caller.webservices:
            return None, None
        if attributes.get("is_licenced", True) and not caller.licensed:
            return None, None

        return {ORGANIZATION_ROLE_ACCESS_KEY: {"client": [caller.client_id]}}, None

    @classmethod
    async def add_statement_access_constraints(cls, stmt: Select, or_where: BinaryExpression, context,
                                               entity_class: Optional[Type[EntityInterface]]
                                               ) -> Tuple[Select, BinaryExpression]:
        """No filter of its own: the organization permission applies the client scope it granted."""
        return stmt, or_where
