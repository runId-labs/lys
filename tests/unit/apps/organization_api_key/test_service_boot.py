"""
Unit tests for the boot check of OrganizationApiKeyService: the key permission needs the organization one,
and the secret prefix must be set and fit the hint column.
"""
import asyncio
from unittest.mock import MagicMock, patch

import pytest

from lys.apps.organization_api_key.modules.organization_api_key.services import OrganizationApiKeyService
from lys.apps.organization_api_key.permissions import OrganizationApiKeyPermission
from lys.apps.organization.permissions import OrganizationPermission


class SubOrganizationPermission(OrganizationPermission):
    pass


def _initialize(permissions, plugin_config=None):
    app_manager = MagicMock()
    app_manager.permissions = permissions
    app_manager.settings.get_plugin_config.return_value = plugin_config or {}
    with patch.object(OrganizationApiKeyService, "app_manager", app_manager):
        asyncio.run(OrganizationApiKeyService.on_initialize())


class TestOnInitialize:

    def test_key_permission_without_organization_permission_refuses_to_start(self):
        with pytest.raises(RuntimeError, match="OrganizationPermission"):
            _initialize([OrganizationApiKeyPermission])

    @pytest.mark.parametrize("permissions", [
        [SubOrganizationPermission, OrganizationApiKeyPermission],
        [OrganizationPermission, OrganizationApiKeyPermission],
        [],
    ])
    def test_starts_with_the_organization_permission_or_without_keys(self, permissions):
        _initialize(permissions)

    @pytest.mark.parametrize("prefix", ["", "p" * 28])
    def test_empty_or_too_long_secret_prefix_refuses_to_start(self, prefix):
        with pytest.raises(RuntimeError, match="secret_prefix"):
            _initialize([OrganizationPermission, OrganizationApiKeyPermission], {"secret_prefix": prefix})

    def test_secret_prefix_filling_the_hint_starts(self):
        _initialize([OrganizationPermission, OrganizationApiKeyPermission], {"secret_prefix": "p" * 27})
