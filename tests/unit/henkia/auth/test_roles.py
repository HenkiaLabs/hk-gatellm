"""Tests for mapping Henkia SSO roles to the gateway's user roles.

This is the authorization boundary of the SSO login: it decides which gateway role a Keycloak
identity gets, and that a login with no recognized role gets none (the caller then refuses it). The
tests pin the agreed mapping, the precedence when several roles are present, that a path-qualified
client role resolves by its last segment, and that unknown roles never leak a privilege.
"""

from litellm.henkia.auth.roles import resolve_litellm_role
from litellm.types.proxy.auth.user_roles import LitellmUserRoles


def test_each_whitelisted_role_maps_to_its_agreed_gateway_role():
    assert resolve_litellm_role(("admin",)) is LitellmUserRoles.PROXY_ADMIN
    assert resolve_litellm_role(("operator",)) is LitellmUserRoles.INTERNAL_USER
    assert resolve_litellm_role(("viewer",)) is LitellmUserRoles.INTERNAL_USER_VIEW_ONLY


def test_admin_outranks_operator_and_viewer_regardless_of_order():
    assert resolve_litellm_role(("viewer", "operator", "admin")) is LitellmUserRoles.PROXY_ADMIN
    assert resolve_litellm_role(("admin", "viewer")) is LitellmUserRoles.PROXY_ADMIN


def test_operator_outranks_viewer():
    assert resolve_litellm_role(("viewer", "operator")) is LitellmUserRoles.INTERNAL_USER


def test_path_qualified_client_role_resolves_by_its_last_segment():
    assert resolve_litellm_role(("/henkia-gatellm/admin",)) is LitellmUserRoles.PROXY_ADMIN
    assert resolve_litellm_role(("henkia-gatellm/operator",)) is LitellmUserRoles.INTERNAL_USER


def test_role_matching_ignores_case():
    assert resolve_litellm_role(("ADMIN",)) is LitellmUserRoles.PROXY_ADMIN


def test_unknown_roles_grant_nothing():
    assert resolve_litellm_role(("default-roles-henkia", "offline_access", "uma_authorization")) is None


def test_no_roles_grant_nothing():
    assert resolve_litellm_role(()) is None


def test_a_substring_of_a_whitelisted_role_does_not_match():
    assert resolve_litellm_role(("administrator", "superviewer")) is None
