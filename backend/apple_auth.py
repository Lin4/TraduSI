"""Sign in with Apple (iPhone).

Apple: the app sends the identity token from AppleAuthentication.signInAsync; we verify it against Apple's
public keys (issuer + audience = our bundle id or Expo Go) and key users on the token's `sub`.
Token revocation on account deletion needs an Apple Sign in with Apple key (APPLE_TEAM_ID, APPLE_KEY_ID,
APPLE_PRIVATE_KEY); without it sign-in still works and revocation is skipped.
"""
import asyncio
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
import jwt
from fastapi import HTTPException
from pydantic import BaseModel, Field

ISSUER = "https://appleid.apple.com"
_jwks = jwt.PyJWKClient(f"{ISSUER}/auth/keys", cache_keys=True)


def audiences() -> list:
    raw = os.environ.get("APPLE_AUDIENCES") or "com.optiiq.app,host.exp.Exponent"
    return [a.strip() for a in raw.split(",") if a.strip()]


def verify_identity_token(token: str) -> Dict[str, Any]:
    key = _jwks.get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=["RS256"], audience=audiences(), issuer=ISSUER)


def _client_secret(client_id: str) -> Optional[str]:
    team, kid, pem = os.environ.get("APPLE_TEAM_ID"), os.environ.get("APPLE_KEY_ID"), os.environ.get("APPLE_PRIVATE_KEY")
    if not (team and kid and pem):
        return None
    now = int(time.time())
    return jwt.encode({"iss": team, "iat": now, "exp": now + 300, "aud": ISSUER, "sub": client_id},
                      pem.replace("\\n", "\n"), algorithm="ES256", headers={"kid": kid})


async def _apple_post(path: str, data: Dict[str, str]) -> httpx.Response:
    async with httpx.AsyncClient(timeout=15.0) as cli:
        return await cli.post(f"{ISSUER}{path}", data=data)


async def exchange_code(code: str, client_id: str) -> Optional[str]:
    """Authorization code -> Apple refresh token (kept only to revoke it when the account is deleted)."""
    secret = _client_secret(client_id)
    if not secret or not code:
        return None
    r = await _apple_post("/auth/token", {"client_id": client_id, "client_secret": secret, "code": code,
                                          "grant_type": "authorization_code"})
    return r.json().get("refresh_token") if r.status_code == 200 else None


async def revoke(refresh_token: str, client_id: str) -> bool:
    secret = _client_secret(client_id)
    if not secret or not refresh_token:
        return False
    r = await _apple_post("/auth/revoke", {"client_id": client_id, "client_secret": secret, "token": refresh_token,
                                           "token_type_hint": "refresh_token"})
    return r.status_code == 200


class AppleReq(BaseModel):
    identity_token: str = Field(min_length=20)
    authorization_code: Optional[str] = None
    full_name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=200)


def _now():
    return datetime.now(timezone.utc)


def register(router, *, db, start_session, logger):
    @router.post("/auth/apple")
    async def apple_sign_in(req: AppleReq):
        try:
            claims = await asyncio.to_thread(verify_identity_token, req.identity_token)
        except Exception as ex:
            logger.warning(f"apple token rejected: {ex}")
            raise HTTPException(401, "Apple sign-in couldn't be verified. Please try again.")
        sub = claims["sub"]
        # only Apple's signed token is trusted for the email (never the request body): linking by an unverified email
        # would let anyone attach their Apple ID to someone else's account
        verified = str(claims.get("email_verified", "")).lower() == "true"
        email = (claims.get("email") or "").strip().lower() if verified else ""
        user = await db.users.find_one({"apple_sub": sub}, {"_id": 0})
        if not user and email:  # same verified email as an existing account -> link it
            user = await db.users.find_one({"email": email}, {"_id": 0})
            if user:
                await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"apple_sub": sub}})
        if not user:
            user = {
                "user_id": f"user_{uuid.uuid4().hex[:12]}", "email": email or f"apple_{sub[:20].replace('.', '')}@users.tradusi.app",
                "name": (req.full_name or "").strip() or (email.split("@")[0] if email else "Trader"), "picture": None,
                "password": None, "plan": None, "questionnaire_complete": False, "consent_signed": False,
                "email_verified": True, "apple_sub": sub, "created_at": _now(),
            }
            await db.users.insert_one(dict(user))
            user.pop("_id", None)
        elif req.full_name and not user.get("name"):
            await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"name": req.full_name.strip()}})
        if req.authorization_code:
            try:
                rt = await exchange_code(req.authorization_code, claims["aud"])
                if rt:
                    await db.users.update_one({"user_id": user["user_id"]},
                                              {"$set": {"apple_refresh_token": rt, "apple_client_id": claims["aud"]}})
            except Exception as ex:
                logger.warning(f"apple code exchange failed: {ex}")
        logger.info(f"apple sign-in {user['user_id']}")
        return await start_session(user)


async def ensure_indexes(db):
    await db.users.create_index("apple_sub", unique=True, partialFilterExpression={"apple_sub": {"$type": "string"}})
