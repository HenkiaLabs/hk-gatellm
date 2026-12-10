"""Mounts the Henkia SSO router on the proxy app, or stays inert.

The proxy calls ``register_henkia_sso(app)`` once at startup. It is a no-op unless the required
``HENKIA_SSO_*`` variables are set, and it degrades gracefully (logs and returns ``False``) when the
``henkia_sso_kit`` package is missing or the config is invalid, so a stock build is never affected.
"""

from typing import TYPE_CHECKING, Final

from litellm._logging import verbose_proxy_logger
from litellm.henkia.auth.settings import HenkiaSsoSettings

if TYPE_CHECKING:
    from fastapi import FastAPI


def register_henkia_sso(app: "FastAPI") -> bool:
    """Mount the Henkia SSO login routes. Returns whether they were mounted."""
    if not HenkiaSsoSettings.configured():
        return False
    try:
        from litellm.henkia.auth.router import build_henkia_sso_router
    except ImportError as missing:
        verbose_proxy_logger.warning("HENKIA_SSO_* is set but henkia_sso_kit is not installed: %s", missing)
        return False
    try:
        settings: Final = HenkiaSsoSettings.from_env()
    except ValueError as invalid:
        verbose_proxy_logger.warning("Henkia SSO configuration is invalid: %s", invalid)
        return False
    app.include_router(build_henkia_sso_router(settings))
    verbose_proxy_logger.info("Henkia SSO login mounted at %s", settings.kit.routes_prefix)
    return True
