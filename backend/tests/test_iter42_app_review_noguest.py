# Apple App Review fixes (guest removed): Apple sign-in rejection, no guest endpoint, AI consent gating, account deletion, privacy policy
import os
import sys
import uuid
from datetime import datetime, timezone

import bcrypt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
from atlas import shared_mongo_url  # noqa: E402


def _base():
    url = None
    for line in open("/app/frontend/.env"):
        if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
            url = line.split("=", 1)[1].strip().strip('"')
    return url.rstrip("/") + "/api"


API = _base()
T = 120
mdb = MongoClient(shared_mongo_url(os.environ))[os.environ["SHARED_DB_NAME"]]
PW = "TestPass123!"
LIN = ("lin.kandasamy@gmail.com", "Linges1@12")


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


def make_user():
    uid = f"user_test{uuid.uuid4().hex[:10]}"
    email = f"delivered+deltest{uuid.uuid4().hex[:6]}@resend.dev"
    mdb.users.insert_one({"user_id": uid, "email": email, "name": "TEST_Del", "picture": None,
                          "password": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "plan": "free",
                          "questionnaire_complete": True, "consent_signed": True, "email_verified": True,
                          "created_at": datetime.now(timezone.utc)})
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": PW}, timeout=T)
    assert r.status_code == 200, r.text
    return uid, email, r.json()["session_token"]


def drop_user(uid):
    for c in ("users", "watchlist", "alerts", "user_sessions", "usage", "ai_chats", "ai_messages", "plan_events",
              "strategies", "lesson_progress"):
        mdb[c].delete_many({"user_id": uid})


@pytest.fixture(scope="module")
def lin():
    r = requests.post(f"{API}/auth/login", json={"email": LIN[0], "password": LIN[1]}, timeout=T)
    assert r.status_code == 200, r.text
    tok = r.json()["session_token"]
    orig = mdb.users.find_one({"email": LIN[0]}, {"_id": 0, "ai_consent": 1}).get("ai_consent")
    yield tok
    # restore consent to OFF
    requests.post(f"{API}/user/ai-consent", headers=H(tok), json={"granted": False}, timeout=T)
    if orig is None:
        mdb.users.update_one({"email": LIN[0]}, {"$unset": {"ai_consent": ""}})


# --- auth endpoints
def test_apple_garbage_token():
    r = requests.post(f"{API}/auth/apple", json={"identity_token": "garbage.garbage.garbage-token-xx"}, timeout=T)
    assert r.status_code == 401 and "Apple sign-in couldn't be verified" in r.text


def test_apple_short_token_422():
    assert requests.post(f"{API}/auth/apple", json={"identity_token": "x"}, timeout=T).status_code == 422


def test_guest_removed():
    r = requests.post(f"{API}/auth/guest", json={"device_id": f"testdev-{uuid.uuid4().hex}"}, timeout=T)
    assert r.status_code in (404, 405), r.status_code


# --- AI consent gating (lin.kandasamy, consent OFF)
class TestAIConsentLin:
    def test_off_and_gated(self, lin):
        r = requests.post(f"{API}/user/ai-consent", headers=H(lin), json={"granted": False}, timeout=T)
        assert r.status_code == 200
        c = r.json()["ai_consent"]
        assert c["granted"] is False and c["version"] == 1 and c["at"]
        me = requests.get(f"{API}/auth/me", headers=H(lin), timeout=T).json()["user"]
        assert "ai_consent" in me and me["ai_consent"]["granted"] is False
        for path, body in [("/assistant/chat", {"message": "hi"}), ("/screener/explain", {"ideas": []}),
                           ("/tts/generate", {"text": "hi"})]:
            rr = requests.post(f"{API}{path}", headers=H(lin), json=body, timeout=T)
            assert rr.status_code == 403, f"{path}: {rr.status_code} {rr.text[:200]}"

    def test_stt_gated(self, lin):
        r = requests.post(f"{API}/stt/transcribe", headers=H(lin), files={"audio": ("a.m4a", b"\x00" * 100, "audio/m4a")}, timeout=T)
        assert r.status_code == 403, f"{r.status_code} {r.text[:200]}"

    def test_stock_analysis_no_ai(self, lin):
        r = requests.post(f"{API}/screener/stock-analysis", headers=H(lin), json={"ticker": "AAPL", "purpose": "swing"}, timeout=T)
        assert r.status_code == 200, r.text[:300]
        res = r.json().get("result", r.json())
        assert res.get("ai_consent_required") is True
        assert res.get("ai_summary")

    def test_stock_analysis_with_ai(self, lin):
        assert requests.post(f"{API}/user/ai-consent", headers=H(lin), json={"granted": True}, timeout=T).json()["ai_consent"]["granted"] is True
        r = requests.post(f"{API}/screener/stock-analysis", headers=H(lin), json={"ticker": "AAPL", "purpose": "swing"}, timeout=T)
        assert r.status_code == 200, r.text[:300]
        res = r.json().get("result", r.json())
        print("AI summary:", str(res.get("ai_summary"))[:200])
        assert not res.get("ai_consent_required")
        assert res.get("ai_summary")
        requests.post(f"{API}/user/ai-consent", headers=H(lin), json={"granted": False}, timeout=T)
        assert requests.post(f"{API}/assistant/chat", headers=H(lin), json={"message": "hi"}, timeout=T).status_code == 403


def test_new_user_consent_null():
    uid, _, tok = make_user()
    try:
        me = requests.get(f"{API}/auth/me", headers=H(tok), timeout=T).json()["user"]
        assert me.get("ai_consent") is None
    finally:
        drop_user(uid)


# --- privacy policy
def test_privacy_policy():
    r = requests.get(f"{API}/privacy-policy", timeout=T)
    assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")
    for w in ("Anthropic", "Claude", "ElevenLabs", "Emergent"):
        assert w in r.text, w
    low = r.text.lower()
    assert "guest" not in low and "without an account" not in low


# --- account deletion (throwaway user only)
def test_account_delete():
    uid, email, tok = make_user()
    try:
        assert requests.post(f"{API}/watchlist/add", headers=H(tok), json={"ticker": "AAPL"}, timeout=T).status_code == 200
        a = requests.post(f"{API}/alerts/add", headers=H(tok), json={"ticker": "AAPL", "kind": "price_above", "threshold": 9999}, timeout=T)
        assert a.status_code == 200, a.text
        mdb.payment_transactions.insert_one({"user_id": uid, "TEST_": True, "amount": 0})
        assert requests.post(f"{API}/account/delete", headers=H(tok), json={"confirm": "nope"}, timeout=T).status_code == 400
        assert mdb.users.count_documents({"user_id": uid}) == 1
        assert requests.post(f"{API}/account/delete", headers=H(tok), json={"confirm": "DELETE"}, timeout=T).status_code == 200
        assert requests.get(f"{API}/auth/me", headers=H(tok), timeout=T).status_code == 401
        for c in ("users", "watchlist", "alerts", "user_sessions"):
            assert mdb[c].count_documents({"user_id": uid}) == 0, c
        assert mdb.payment_transactions.count_documents({"user_id": uid}) == 1
        r = requests.post(f"{API}/auth/login", json={"email": email, "password": PW}, timeout=T)
        assert r.status_code in (400, 401, 404), r.status_code
    finally:
        mdb.payment_transactions.delete_many({"user_id": uid, "TEST_": True})
        drop_user(uid)
