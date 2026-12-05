"""
Unit tests for the API key input models: the key name is required, trimmed and bounded; an expiry
date without a time zone is read as UTC.
"""
from datetime import UTC, datetime, timedelta, timezone

import pytest

from lys.apps.organization_api_key.errors import INVALID_ORGANIZATION_API_KEY_NAME
from lys.apps.organization_api_key.modules.organization_api_key.models import (
    CreateOrganizationApiKeyInputModel,
    RenameOrganizationApiKeyInputModel,
    clean_key_name,
)
from lys.core.errors import LysError


class TestKeyName:

    def test_name_is_trimmed(self):
        assert clean_key_name("  Nightly upload  ") == "Nightly upload"
        assert RenameOrganizationApiKeyInputModel(name=" Import ").name == "Import"

    @pytest.mark.parametrize("name", ["", "   ", "x" * 101])
    def test_empty_or_too_long_name_is_refused(self, name):
        with pytest.raises(LysError) as raised:
            clean_key_name(name)
        assert raised.value.detail == INVALID_ORGANIZATION_API_KEY_NAME[1]

    def test_name_at_the_limit_is_kept(self):
        assert clean_key_name("x" * 100) == "x" * 100


class TestExpiresAt:

    @staticmethod
    def _model(expires_at):
        return CreateOrganizationApiKeyInputModel(
            client_id={"node_id": "8c1f0f4e-3a5b-4c6d-9e7f-0a1b2c3d4e5f"},
            name="Import",
            role_codes=["API_ROLE"],
            expires_at=expires_at,
        )

    def test_naive_expiry_is_read_as_utc(self):
        assert self._model(datetime(2030, 1, 1, 12)).expires_at == datetime(2030, 1, 1, 12, tzinfo=UTC)

    def test_aware_expiry_is_kept(self):
        paris = timezone(timedelta(hours=1))
        assert self._model(datetime(2030, 1, 1, 12, tzinfo=paris)).expires_at.tzinfo is paris

    def test_no_expiry(self):
        assert self._model(None).expires_at is None
