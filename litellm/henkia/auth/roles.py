"""Maps Henkia SSO roles to the gateway's own user roles.

The id token's ``roles`` claim is intersected against a fixed whitelist, each value compared by its
last path segment so a Keycloak client role such as ``henkia-gatellm/admin`` resolves, and the
highest privilege present wins. A login carrying none of the whitelisted roles maps to nothing, and
the caller refuses it without provisioning an account. This mirrors henkia_rag's role mapping.
"""

from typing import Final

from litellm.types.proxy.auth.user_roles import LitellmUserRoles

HENKIA_SSO_ROLE_PRECEDENCE: Final = (
    ("admin", LitellmUserRoles.PROXY_ADMIN),
    ("operator", LitellmUserRoles.INTERNAL_USER),
    ("viewer", LitellmUserRoles.INTERNAL_USER_VIEW_ONLY),
)


def _last_segment(role: str) -> str:
    return role.rsplit("/", 1)[-1].strip().lower()


def resolve_litellm_role(sso_roles: tuple[str, ...]) -> LitellmUserRoles | None:
    """The highest-privilege gateway role the SSO roles grant, or ``None`` when none is recognized."""
    present: Final = frozenset(_last_segment(role) for role in sso_roles if role)
    return next(
        (litellm_role for name, litellm_role in HENKIA_SSO_ROLE_PRECEDENCE if name in present),
        None,
    )
