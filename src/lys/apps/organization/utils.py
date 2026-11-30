"""
The organisation a connected user is acting for, read from the JWT claims.

The "organizations" claim (OrganizationAuthService) maps every client the user belongs to,
as an owner or through a client user role. A page names the client the user picked as the
ClientNode GlobalID of its clientId param (the client selector of lys-front). These helpers
combine the two for a consumer that needs one client for a request — what an AI assistant
passes to its tools, the client a quota is counted on.
"""
from typing import Any, Mapping, Optional

from lys.apps.organization.consts import CLIENT_NODE_TYPE
from lys.core.graphql.client import decode_global_id


def resolve_current_client(
    connected_user: Optional[Mapping[str, Any]],
    requested_client_id: Optional[str],
    *,
    claims_only: bool = False,
) -> Optional[str]:
    """
    The raw id of the client the user is acting for, or None when none can be told.

    A user who belongs to organisations gets one of them, never another: the requested
    client when it is one of them, else their only one; with several and no match, None.
    A user who belongs to none (a super user, a platform role) picks a client in the
    selector: the requested client is theirs to act for when it is a ClientNode GlobalID —
    what they may read in it stays decided by each webservice's own access check.

    Args:
        connected_user: The JWT claims of the connected user
        requested_client_id: The client the page names: a ClientNode GlobalID (or, among the
            user's own organisations, their raw id)
        claims_only: Resolve from the user's organisations alone, never from the request for a
            user who has none — for a value that must not be chosen by the client, such as the
            client a quota is counted on

    Returns:
        The client's raw id, or None
    """
    organizations = (connected_user or {}).get("organizations") or {}
    requested = _raw_client_id(requested_client_id)

    if organizations:
        if requested in organizations:
            return requested
        if requested_client_id in organizations:
            return requested_client_id
        if len(organizations) == 1:
            return next(iter(organizations))
        return None

    if claims_only:
        return None
    return requested


def _raw_client_id(value: Optional[str]) -> Optional[str]:
    """The raw id a ClientNode GlobalID carries; None for anything else (another type, a raw id)."""
    decoded = decode_global_id(value)
    if decoded is None:
        return None
    type_name, _, node_id = decoded.partition(":")
    return node_id if type_name == CLIENT_NODE_TYPE else None
