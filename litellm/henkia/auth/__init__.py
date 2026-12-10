"""Henkia's interactive SSO login for the gateway dashboard.

Validates the company's Keycloak login once (Authorization Code + PKCE, through the sso-kit) and then
mints the gateway's own UI-session cookie, the same credential every other login path uses. It builds
only on MIT primitives and never calls the enterprise-gated ``/sso/*`` handler. See
``litellm/henkia/sso/README.md`` for the architecture and the live-test runbook.
"""
