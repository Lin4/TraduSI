"""App Store privacy requirements: AI data-sharing permission, in-app account deletion, public privacy policy page."""
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

import apple_auth

POLICY_FILE = Path(__file__).parent / "data" / "privacy_policy.html"
AI_CONSENT_VERSION = 1
# every collection that stores a user's own data (app + the web app sharing this database)
USER_COLLECTIONS = ("ai_chats", "ai_messages", "alert_events", "alerts", "broadcast_reads", "lesson_progress", "usage",
                    "plan_events", "saved_scans", "strategies", "watchlist", "pf_accounts", "pf_history", "pf_positions")


class AIConsentReq(BaseModel):
    granted: bool


class DeleteAccountReq(BaseModel):
    confirm: str


def ai_allowed(user: dict) -> bool:
    return bool((user.get("ai_consent") or {}).get("granted"))


def require_ai(user: dict) -> None:
    if not ai_allowed(user):
        raise HTTPException(403, "Turn on AI features first: open Profile > AI features and tap Allow.")


def register(router, *, db, get_user, cancel_stripe, logger):
    @router.post("/user/ai-consent")
    async def set_ai_consent(req: AIConsentReq, authorization: Optional[str] = Header(default=None)):
        user = await get_user(authorization)
        consent = {"granted": req.granted, "at": datetime.now(timezone.utc).isoformat(), "version": AI_CONSENT_VERSION}
        await db.users.update_one({"user_id": user["user_id"]}, {"$set": {"ai_consent": consent}})
        return {"ok": True, "ai_consent": consent}

    @router.post("/account/delete")
    async def delete_account(req: DeleteAccountReq, authorization: Optional[str] = Header(default=None)):
        user = await get_user(authorization)
        if req.confirm.strip().upper() != "DELETE":
            raise HTTPException(400, "Type DELETE to confirm.")
        uid = user["user_id"]
        raw = await db.users.find_one({"user_id": uid}, {"_id": 0}) or {}
        if raw.get("stripe_subscription_id"):  # stop future card charges before the account disappears
            try:
                await cancel_stripe(raw["stripe_subscription_id"])
            except Exception as ex:
                logger.error(f"delete {uid}: cancel stripe failed: {ex}")
                raise HTTPException(400, "Couldn't cancel your card subscription. Please try again in a minute.")
        if raw.get("apple_refresh_token"):
            try:
                await apple_auth.revoke(raw["apple_refresh_token"], raw.get("apple_client_id") or apple_auth.audiences()[0])
            except Exception as ex:
                logger.warning(f"delete {uid}: apple revoke failed: {ex}")
        for name in USER_COLLECTIONS:
            await db[name].delete_many({"user_id": uid})
        await db.referrals.delete_many({"$or": [{"referrer_id": uid}, {"friend_id": uid}]})
        await db.auth_codes.delete_many({"_id": {"$regex": f":{uid}$"}})  # pending reset / email-change codes
        if raw.get("email"):
            await db.email_verifications.delete_many({"email": raw["email"]})
        await db.users.delete_one({"user_id": uid})
        await db.user_sessions.delete_many({"user_id": uid})
        logger.info(f"account deleted: {uid}")  # payment receipts (payment_transactions) are kept for tax records
        return {"ok": True}

    @router.get("/privacy-policy", response_class=HTMLResponse)
    async def privacy_policy():
        return HTMLResponse(POLICY_FILE.read_text(encoding="utf-8"))
