"""
Unit tests for OrganizationApiKeyPermission.

A key reaches a webservice only when it declares ORGANIZATION_API_KEY, a role of the key grants it and the
licence allows it; a refused key answers INVALID_ORGANIZATION_API_KEY; a connected user always wins.
"""
import asyncio
from unittest.mock import MagicMock

import pytest

from lys.apps.organization_api_key.errors import INVALID_ORGANIZATION_API_KEY_ERROR
from lys.apps.organization_api_key.modules.organization_api_key.models import OrganizationApiKeyCaller
from lys.apps.organization_api_key.permissions import OrganizationApiKeyPermission
from lys.core.consts.permissions import ORGANIZATION_ROLE_ACCESS_KEY

WEBSERVICE = "import_data"
CALLER = OrganizationApiKeyCaller(
    key_id="key-1", client_id="client-1", webservices=frozenset({WEBSERVICE}), licensed=True
)
GRANTED = {ORGANIZATION_ROLE_ACCESS_KEY: {"client": ["client-1"]}}


def _context(caller=None, refused=False, connected_user=None, access_levels=("ORGANIZATION_API_KEY",),
             is_licenced=True):
    context = MagicMock()
    context.connected_user = connected_user
    state = {"organization_api_key_caller": caller, "organization_api_key_refused": refused}
    context.get_from_request_state.side_effect = lambda name, default=None: state.get(name, default)
    context.app_manager.registry.webservices = {
        WEBSERVICE: {"attributes": {"access_levels": list(access_levels), "is_licenced": is_licenced}}
    }
    return context


def _check(context, webservice=WEBSERVICE):
    return asyncio.run(OrganizationApiKeyPermission.check_webservice_permission(webservice, context))


class TestCheckWebservicePermission:

    def test_granted_with_the_access_of_a_member_of_the_key_client(self):
        assert _check(_context(CALLER)) == (GRANTED, None)

    def test_webservice_not_open_to_keys_is_not_granted(self):
        assert _check(_context(CALLER, access_levels=("ROLE", "ORGANIZATION_ROLE"))) == (None, None)

    def test_webservice_outside_the_key_roles_is_not_granted(self):
        assert _check(_context(CALLER), webservice="unknown_webservice") == (None, None)

    @pytest.mark.parametrize("is_licenced, expected", [(True, (None, None)), (False, (GRANTED, None))])
    def test_unlicensed_client_reaches_only_unlicensed_webservices(self, is_licenced, expected):
        caller = OrganizationApiKeyCaller("key-1", "client-1", frozenset({WEBSERVICE}), licensed=False)
        assert _check(_context(caller, is_licenced=is_licenced)) == expected

    def test_refused_key_answers_invalid_organization_api_key(self):
        assert _check(_context(refused=True)) == (None, INVALID_ORGANIZATION_API_KEY_ERROR)

    def test_connected_user_wins_over_any_key(self):
        assert _check(_context(CALLER, connected_user={"sub": "user-1"})) == (None, None)
        assert _check(_context(refused=True, connected_user={"sub": "user-1"})) == (None, None)

    def test_request_without_key_is_left_to_other_permissions(self):
        assert _check(_context()) == (None, None)

    def test_adds_no_row_filter_of_its_own(self):
        stmt, or_where = MagicMock(), MagicMock()
        constrained = OrganizationApiKeyPermission.add_statement_access_constraints(stmt, or_where, MagicMock(), None)
        assert asyncio.run(constrained) == (stmt, or_where)
