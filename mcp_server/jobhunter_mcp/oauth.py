"""Optional resource server for one owner. The deployment supplies the issuer."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlsplit

import anyio
import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from pydantic import AnyHttpUrl

FIELDS = ("ISSUER", "JWKS_URL", "RESOURCE_URL", "OWNER_SUB", "CLIENT_IDS", "SCOPE")


def endpoint(value: str) -> AnyHttpUrl:
    try:
        url = AnyHttpUrl(value)
    except ValueError:
        raise RuntimeError("Invalid OAuth endpoint URL") from None
    if url.scheme != "https" or url.username or url.password or "#" in value or "?" in value:
        raise RuntimeError("OAuth requires HTTPS URLs without credentials, queries or fragments")
    return url


class OwnerVerifier:
    """Use only operator-configured signing keys and a single trusted issuer."""

    def __init__(self, settings: dict[str, str], audience: str, clients: set[str]):
        self.issuer = settings["ISSUER"]
        self.audience = audience
        self.clients = clients
        self.owner = settings["OWNER_SUB"]
        self.keys = jwt.PyJWKClient(str(endpoint(settings["JWKS_URL"])), timeout=5)

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            return await anyio.to_thread.run_sync(self._verify, token)
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, OSError):
            # Deny invalid credentials and key lookup failures without logging bearer data.
            return None

    def _verify(self, token: str) -> AccessToken | None:
        key = self.keys.get_signing_key_from_jwt(token)
        verified = jwt.decode_complete(
            token,
            key,
            algorithms=["RS256"],
            issuer=self.issuer,
            audience=self.audience,
            options={"require": ["exp", "sub", "client_id", "aud", "iss"]},
        )
        claims = verified["payload"]
        # Require explicit access tokens or RFC 9068 JWTs. Never accept an ID token.
        if "token_use" in claims:
            if claims["token_use"] != "access":
                return None
        elif verified["header"].get("typ") != "at+jwt":
            return None
        client = claims["client_id"]
        scope = claims.get("scope", "")
        if not isinstance(client, str) or client not in self.clients:
            return None
        if claims["sub"] != self.owner or not isinstance(scope, str):
            return None
        return AccessToken(
            token=token,
            client_id=client,
            subject=self.owner,
            scopes=scope.split(" "),
            expires_at=claims["exp"],
            resource=self.audience,
            claims={"iss": self.issuer},
        )


def oauth_settings(hosts: list[str], token: str) -> dict[str, Any]:
    values = {name: os.getenv("MCP_OAUTH_" + name) for name in FIELDS}
    if all(value is None for value in values.values()):
        return {}
    if token:
        raise RuntimeError("Remove MCP_AUTH_TOKEN before configuring MCP_OAUTH_*")
    settings = {name: (value or "").strip() for name, value in values.items()}
    for name, value in settings.items():
        if not value:
            raise RuntimeError(f"OAuth requires MCP_OAUTH_{name}")
    issuer = endpoint(settings["ISSUER"])
    if str(issuer) != settings["ISSUER"]:
        raise RuntimeError("MCP_OAUTH_ISSUER must exactly match the canonical SDK discovery URL")
    resource = endpoint(settings["RESOURCE_URL"])
    if resource.path != "/mcp" or urlsplit(str(resource)).netloc not in hosts:
        raise RuntimeError("MCP_OAUTH_RESOURCE_URL must use /mcp and a host in MCP_ALLOWED_HOSTS")
    if str(resource) != settings["RESOURCE_URL"]:
        raise RuntimeError("Use the canonical HTTPS MCP resource URL")
    clients = {v.strip() for v in settings["CLIENT_IDS"].split(",")}
    scope = settings["SCOPE"]
    if any(not client or "*" in client for client in clients) or len(scope.split()) != 1:
        raise RuntimeError("Specify explicit MCP_OAUTH_CLIENT_IDS and one MCP_OAUTH_SCOPE")
    return {
        "auth": AuthSettings(
            issuer_url=issuer,
            resource_server_url=resource,
            required_scopes=[scope],
            validate_token_resource=True,
        ),
        "token_verifier": OwnerVerifier(settings, str(resource), clients),
    }
