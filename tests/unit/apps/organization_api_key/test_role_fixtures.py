"""
Unit tests for the API key admin role: it lists every webservice managing the client's keys.
"""
from lys.apps.organization_api_key.modules.organization_api_key.webservices import (
    OrganizationApiKeyMutation,
    OrganizationApiKeyQuery,
)
from lys.apps.organization_api_key.modules.role.fixtures import ORGANIZATION_API_KEY_ADMIN_ROLE_WEBSERVICES


def test_admin_role_lists_every_key_management_webservice():
    webservices = {
        field.python_name
        for webservice_type in (OrganizationApiKeyQuery, OrganizationApiKeyMutation)
        for field in webservice_type.__strawberry_definition__.fields
    }
    assert set(ORGANIZATION_API_KEY_ADMIN_ROLE_WEBSERVICES) == webservices
