"""Configuration for Henkia's interactive SSO login, read from ``HENKIA_SSO_*`` environment variables.

Wraps the sso-kit's ``SsoKitConfig`` (the OIDC client plus the encrypted pending-sign-in cookie) and
adds the gateway-specific pieces. The integration stays inert until the required variables are set,
so an unconfigured proxy mounts nothing. The kit is imported lazily so this module can be imported
(and ``configured`` consulted) even where ``henkia_sso_kit`` is not installed.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self

if TYPE_CHECKING:
    from henkia_sso_kit import SsoKitConfig

HENKIA_SSO_ENV_PREFIX: Final = "HENKIA_SSO_"
HENKIA_SSO_ROUTES_PREFIX: Final = "/henkia/sso"
HENKIA_SSO_DASHBOARD_PATH: Final = "/ui"
HENKIA_SSO_REQUIRED_VARS: Final = ("ISSUER", "CLIENT_ID", "CLIENT_SECRET", "PUBLIC_URL", "COOKIE_KEY")


def _required(env: Mapping[str, str], name: str) -> str:
    value: Final = env.get(HENKIA_SSO_ENV_PREFIX + name, "").strip()
    if not value:
        raise ValueError(f"missing environment variable {HENKIA_SSO_ENV_PREFIX}{name}")
    return value


def _optional(env: Mapping[str, str], name: str) -> str | None:
    value: Final = env.get(HENKIA_SSO_ENV_PREFIX + name, "").strip()
    return value or None


@dataclass(frozen=True, slots=True)
class HenkiaSsoSettings:
    kit: SsoKitConfig
    default_team_id: str | None

    @staticmethod
    def configured(environ: Mapping[str, str] | None = None) -> bool:
        """Whether every required ``HENKIA_SSO_*`` variable is present, without importing the kit or
        validating the values. The mount consults this to stay inert when unconfigured."""
        env: Final = os.environ if environ is None else environ
        return all(env.get(HENKIA_SSO_ENV_PREFIX + name, "").strip() for name in HENKIA_SSO_REQUIRED_VARS)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Self:
        from henkia_sso_kit import SsoKitConfig

        env: Final = os.environ if environ is None else environ
        kit: Final = SsoKitConfig(
            issuer=_required(env, "ISSUER"),
            client_id=_required(env, "CLIENT_ID"),
            client_secret=_required(env, "CLIENT_SECRET"),
            public_url=_required(env, "PUBLIC_URL"),
            cookie_key=_required(env, "COOKIE_KEY"),
            internal_base_url=_optional(env, "INTERNAL_BASE_URL"),
            cookie_name=_optional(env, "COOKIE_NAME"),
            routes_prefix=HENKIA_SSO_ROUTES_PREFIX,
            post_logout_path=HENKIA_SSO_DASHBOARD_PATH,
            error_path=HENKIA_SSO_DASHBOARD_PATH,
        )
        return cls(kit=kit, default_team_id=_optional(env, "DEFAULT_TEAM_ID"))
