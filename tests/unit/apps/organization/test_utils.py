"""
Tests for lys.apps.organization.utils.resolve_current_client.
"""
from lys.apps.organization.utils import resolve_current_client
from lys.core.graphql.client import build_global_id

RAW = "7e1195df-f3cf-48be-9acd-d715322a225a"
CLIENT_GID = build_global_id("ClientNode", RAW)


def _member(*client_ids):
    return {"sub": "u-1", "organizations": {cid: {"level": "client", "webservices": []} for cid in client_ids}}


class TestMember:
    """A user who belongs to organisations acts for one of them, never another."""

    def test_no_claims_and_no_request_is_none(self):
        assert resolve_current_client(None, None) is None
        assert resolve_current_client({}, None) is None
        assert resolve_current_client({"organizations": {}}, None) is None

    def test_single_organisation_without_request(self):
        assert resolve_current_client(_member("client-1"), None) == "client-1"

    def test_requested_global_id_chooses_among_the_organisations(self):
        assert resolve_current_client(_member("client-1", RAW), CLIENT_GID) == RAW

    def test_requested_raw_id_chooses_among_the_organisations(self):
        assert resolve_current_client(_member("client-1", "client-2"), "client-2") == "client-2"

    def test_a_foreign_request_falls_back_on_the_only_organisation(self):
        assert resolve_current_client(_member("client-1"), CLIENT_GID) == "client-1"

    def test_several_organisations_and_no_match_is_none(self):
        assert resolve_current_client(_member("client-1", "client-2"), None) is None
        assert resolve_current_client(_member("client-1", "client-2"), CLIENT_GID) is None

    def test_claims_only_changes_nothing_for_a_member(self):
        assert resolve_current_client(_member("client-1", RAW), CLIENT_GID, claims_only=True) == RAW


class TestUserWithoutOrganisations:
    """A super user or a platform role belongs to no organisation and picks one in the selector."""

    SUPER_USER = {"sub": "admin-1", "is_super_user": True}

    def test_the_selected_client_is_taken(self):
        assert resolve_current_client(self.SUPER_USER, CLIENT_GID) == RAW

    def test_no_selection_is_none(self):
        assert resolve_current_client(self.SUPER_USER, None) is None
        assert resolve_current_client(self.SUPER_USER, "") is None

    def test_an_id_of_another_type_is_never_a_client(self):
        assert resolve_current_client(self.SUPER_USER, build_global_id("CompanyNode", RAW)) is None

    def test_a_raw_id_is_never_taken(self):
        assert resolve_current_client(self.SUPER_USER, RAW) is None

    def test_claims_only_never_takes_the_request(self):
        assert resolve_current_client(self.SUPER_USER, CLIENT_GID, claims_only=True) is None
