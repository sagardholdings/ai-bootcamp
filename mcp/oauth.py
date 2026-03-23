"""
OAuth / JWT utilities for the Financial Advisors demo.

Provides:
  - generate_keypair()  — creates RSA keypair and writes jwks.json
  - generate_token()    — signs a JWT with the given scope and subject
  - verify_token()      — verifies a JWT against the stored JWKS
"""

import json
import time
import base64
from pathlib import Path

import jwt as pyjwt
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization

DEFAULT_ISSUER = "https://demo.issuer.local"
DEFAULT_AUDIENCE = "finance-mcp"
DEFAULT_TTL = 600  # 10 minutes

# Module-level key cache so we reuse the same keypair across calls
_private_key = None
_public_key = None
_jwks_path: Path | None = None


def _base64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _base64url_decode(data: str) -> bytes:
    padding = 4 - len(data) % 4
    if padding != 4:
        data += "=" * padding
    return base64.urlsafe_b64decode(data)


def generate_keypair(jwks_dir: Path) -> Path:
    """Generate an RSA keypair and write the public key to jwks.json. Returns the path."""
    global _private_key, _public_key, _jwks_path

    _private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend(),
    )
    _public_key = _private_key.public_key()

    # Export public key as JWK
    pub_numbers = _public_key.public_numbers()
    n_bytes = pub_numbers.n.to_bytes((pub_numbers.n.bit_length() + 7) // 8, "big")
    e_bytes = pub_numbers.e.to_bytes((pub_numbers.e.bit_length() + 7) // 8, "big")

    jwk = {
        "kty": "RSA",
        "n": _base64url_encode(n_bytes),
        "e": _base64url_encode(e_bytes),
        "kid": "demo-key",
        "use": "sig",
    }

    jwks_dir.mkdir(parents=True, exist_ok=True)
    _jwks_path = jwks_dir / "jwks.json"
    _jwks_path.write_text(json.dumps({"keys": [jwk]}, indent=2))
    return _jwks_path


def generate_token(
    scope: str,
    sub: str = "",
    issuer: str = DEFAULT_ISSUER,
    audience: str = DEFAULT_AUDIENCE,
    ttl: int = DEFAULT_TTL,
) -> dict:
    """Sign a JWT with the given scope/sub. Returns {token, scope, sub, issuer}."""
    if _private_key is None:
        raise RuntimeError("Call generate_keypair() first")

    now = int(time.time())
    payload = {
        "scope": scope,
        "iat": now,
        "exp": now + ttl,
        "iss": issuer,
        "aud": audience,
    }
    if sub:
        payload["sub"] = sub

    token = pyjwt.encode(
        payload,
        _private_key,
        algorithm="RS256",
        headers={"kid": "demo-key"},
    )

    return {
        "token": token,
        "scope": scope,
        "sub": sub or None,
        "issuer": issuer,
    }


def verify_token(
    token: str,
    jwks_path: Path | str | None = None,
    issuer: str = DEFAULT_ISSUER,
    audience: str = DEFAULT_AUDIENCE,
) -> dict:
    """Verify a JWT and return {role, sub}."""
    path = Path(jwks_path) if jwks_path else _jwks_path
    if not path or not path.exists():
        raise ValueError("JWKS file not found")

    jwks = json.loads(path.read_text())
    header = pyjwt.get_unverified_header(token)
    kid = header.get("kid")

    keys = jwks.get("keys", [])
    jwk = next((k for k in keys if k.get("kid") == kid), None) if kid else (keys[0] if keys else None)
    if not jwk:
        raise ValueError("No matching key in JWKS")

    n = int.from_bytes(_base64url_decode(jwk["n"]), "big")
    e = int.from_bytes(_base64url_decode(jwk["e"]), "big")
    public_key = RSAPublicNumbers(e, n).public_key(default_backend())

    kwargs = {"algorithms": ["RS256"]}
    if issuer:
        kwargs["issuer"] = issuer
    if audience:
        kwargs["audience"] = audience

    payload = pyjwt.decode(token, public_key, **kwargs)

    scope_value = payload.get("scope", "")
    scopes = scope_value if isinstance(scope_value, list) else [s.strip() for s in scope_value.split() if s.strip()]

    role = _role_from_scopes(scopes)
    if not role:
        raise ValueError("No valid role scope in token")

    return {"role": role, "sub": payload.get("sub", "")}


SCOPE_TO_ROLE = {
    "fa:consumer": "consumer",
    "fa:advisor_profile": "advisor_profile",
    "fa:advisor_retirement": "advisor_retirement",
    "fa:admin": "admin",
}

ROLE_TO_SCOPE = {v: k for k, v in SCOPE_TO_ROLE.items()}


def _role_from_scopes(scopes: list[str]) -> str | None:
    for scope in ["fa:admin", "fa:advisor_retirement", "fa:advisor_profile", "fa:consumer"]:
        if scope in scopes:
            return SCOPE_TO_ROLE[scope]
    return None
