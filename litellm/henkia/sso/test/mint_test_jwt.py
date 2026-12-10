"""Mint Henkia-shaped JWTs against a local JWKS to test the gateway's JWT auth
without the real Keycloak.

This lets you prove the gateway-side integration (issuer, audience, JWKS, and the
admin/operator/viewer role mapping) in isolation. Point the gateway's
litellm_jwtauth issuer/jwks at the local files this produces, then send the minted
token as `Authorization: Bearer`.

Requires: pyjwt, cryptography  (pip install pyjwt cryptography)

Usage:
    python mint_test_jwt.py genkey                 # writes rsa_private.pem + jwks.json
    python mint_test_jwt.py token --role admin     # prints a JWT; also operator / viewer

Serve the JWKS so the gateway can fetch it:
    python -m http.server 9400   # jwks.json then at http://localhost:9400/jwks.json
and set in the gateway config:
    HENKIA_SSO_ISSUER=http://localhost:9400
    HENKIA_SSO_JWKS_URL=http://localhost:9400/jwks.json
    HENKIA_SSO_AUDIENCE=henkia-gatellm
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path
from typing import Final

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

HERE: Final = Path(__file__).resolve().parent
KEY_PATH: Final = HERE / "rsa_private.pem"
JWKS_PATH: Final = HERE / "jwks.json"
KID: Final = "henkia-sso-test"

# The claim shape the gateway config in ../gateway/henkia-sso.config.yaml expects.
ROLE_CLAIMS: Final = {
    "admin": {"scope": "openid email profile litellm_proxy_admin", "litellm_role": ["internal_user"]},
    "operator": {"scope": "openid email profile", "litellm_role": ["internal_user"]},
    "viewer": {"scope": "openid email profile", "litellm_role": ["internal_user_viewer"]},
}


def _b64url_uint(value: int) -> str:
    raw: Final = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def generate_key() -> None:
    key: Final = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    numbers: Final = key.public_key().public_numbers()
    jwks: Final = {
        "keys": [
            {
                "kty": "RSA",
                "use": "sig",
                "alg": "RS256",
                "kid": KID,
                "n": _b64url_uint(numbers.n),
                "e": _b64url_uint(numbers.e),
            }
        ]
    }
    JWKS_PATH.write_text(json.dumps(jwks, indent=2))
    print(f"wrote {KEY_PATH.name} and {JWKS_PATH.name}")


def mint(role: str, issuer: str, audience: str, subject: str) -> str:
    if role not in ROLE_CLAIMS:
        raise SystemExit(f"unknown role {role!r}, expected one of {sorted(ROLE_CLAIMS)}")
    if not KEY_PATH.exists():
        raise SystemExit("no key yet, run: python mint_test_jwt.py genkey")
    private_pem: Final = KEY_PATH.read_bytes()
    now: Final = int(time.time())
    claims: Final = {
        "iss": issuer,
        "aud": audience,
        "sub": subject,
        "preferred_username": subject,
        "email": f"{subject}@henkia.test",
        "iat": now,
        "exp": now + 3600,
        **ROLE_CLAIMS[role],
    }
    return jwt.encode(claims, private_pem, algorithm="RS256", headers={"kid": KID})


def main() -> None:
    parser: Final = argparse.ArgumentParser(description=__doc__)
    sub: Final = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("genkey", help="generate the RSA key and JWKS")
    token_parser: Final = sub.add_parser("token", help="mint a JWT for a role")
    token_parser.add_argument("--role", required=True, choices=sorted(ROLE_CLAIMS))
    token_parser.add_argument("--issuer", default="http://localhost:9400")
    token_parser.add_argument("--audience", default="henkia-gatellm")
    token_parser.add_argument("--subject", default="test.user")
    args: Final = parser.parse_args()

    if args.command == "genkey":
        generate_key()
    elif args.command == "token":
        sys.stdout.write(mint(args.role, args.issuer, args.audience, args.subject) + "\n")


if __name__ == "__main__":
    main()
