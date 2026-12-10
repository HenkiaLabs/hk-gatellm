"""Tests for how Henkia SSO settings are read from the environment.

These assert the gateway-specific wiring this fork owns: that the routes prefix and the derived
redirect URI are the ones the Keycloak client must be registered with, that the dashboard is the
post-login and error landing, that the optional default team is read, and that ``configured`` gates
the mount on exactly the required variables. The sso-kit's own URL/key validation is its contract and
is exercised through, not duplicated here.
"""

import base64
import os

import pytest

from litellm.henkia.auth.settings import (
    HENKIA_SSO_DASHBOARD_PATH,
    HENKIA_SSO_ROUTES_PREFIX,
    HenkiaSsoSettings,
)

_COOKIE_KEY = base64.urlsafe_b64encode(b"\x11" * 32).decode("ascii")


def _complete_env(**overrides: str) -> dict[str, str]:
    env = {
        "HENKIA_SSO_ISSUER": "https://sso.example.com/realms/henkia",
        "HENKIA_SSO_CLIENT_ID": "henkia-gatellm",
        "HENKIA_SSO_CLIENT_SECRET": os.urandom(8).hex(),
        "HENKIA_SSO_PUBLIC_URL": "https://gate.example.com",
        "HENKIA_SSO_COOKIE_KEY": _COOKIE_KEY,
    }
    env.update(overrides)
    return env


def test_from_env_builds_callback_redirect_under_the_henkia_prefix():
    settings = HenkiaSsoSettings.from_env(_complete_env())

    assert settings.kit.routes_prefix == HENKIA_SSO_ROUTES_PREFIX
    assert settings.kit.redirect_uri == "https://gate.example.com/henkia/sso/callback"


def test_from_env_lands_on_the_dashboard_after_login_and_on_error():
    settings = HenkiaSsoSettings.from_env(_complete_env())

    assert settings.kit.post_logout_path == HENKIA_SSO_DASHBOARD_PATH
    assert settings.kit.error_path == HENKIA_SSO_DASHBOARD_PATH
    assert settings.kit.post_logout_redirect_uri == "https://gate.example.com/ui"


def test_from_env_reads_optional_default_team_and_internal_base_url():
    settings = HenkiaSsoSettings.from_env(
        _complete_env(
            HENKIA_SSO_DEFAULT_TEAM_ID="team-abc",
            HENKIA_SSO_INTERNAL_BASE_URL="http://keycloak:8080",
        )
    )

    assert settings.default_team_id == "team-abc"
    assert settings.kit.internal_base_url == "http://keycloak:8080"


def test_from_env_leaves_default_team_unset_when_absent():
    settings = HenkiaSsoSettings.from_env(_complete_env())

    assert settings.default_team_id is None


def test_from_env_rejects_a_missing_required_variable():
    env = _complete_env()
    del env["HENKIA_SSO_CLIENT_SECRET"]

    with pytest.raises(ValueError, match="HENKIA_SSO_CLIENT_SECRET"):
        HenkiaSsoSettings.from_env(env)


def test_configured_requires_every_mandatory_variable():
    assert HenkiaSsoSettings.configured(_complete_env()) is True

    for missing in ("ISSUER", "CLIENT_ID", "CLIENT_SECRET", "PUBLIC_URL", "COOKIE_KEY"):
        env = _complete_env()
        del env[f"HENKIA_SSO_{missing}"]
        assert HenkiaSsoSettings.configured(env) is False, missing


def test_configured_is_false_when_a_required_variable_is_blank():
    assert HenkiaSsoSettings.configured(_complete_env(HENKIA_SSO_PUBLIC_URL="   ")) is False
