# Helper: create/inspect/remove a throwaway TEST user for UI delete-account test. Usage: python _mk_throwaway.py make|check <uid>|drop <uid>
import os
import sys
import uuid
from datetime import datetime, timezone

import bcrypt
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
from atlas import shared_mongo_url  # noqa: E402

mdb = MongoClient(shared_mongo_url(os.environ))[os.environ["SHARED_DB_NAME"]]
cmd = sys.argv[1]
if cmd == "make":
    uid = f"user_test{uuid.uuid4().hex[:10]}"
    email = f"delivered+uidel{uuid.uuid4().hex[:6]}@resend.dev"
    mdb.users.insert_one({"user_id": uid, "email": email, "name": "TEST_UIDel", "picture": None,
                          "password": bcrypt.hashpw(b"TestPass123!", bcrypt.gensalt()).decode(), "plan": "free",
                          "questionnaire_complete": True, "consent_signed": True, "email_verified": True,
                          "created_at": datetime.now(timezone.utc)})
    print(uid, email)
elif cmd == "check":
    uid = sys.argv[2]
    print({c: mdb[c].count_documents({"user_id": uid}) for c in ("users", "user_sessions", "watchlist", "alerts")})
elif cmd == "drop":
    uid = sys.argv[2]
    for c in ("users", "user_sessions", "watchlist", "alerts", "usage", "plan_events"):
        mdb[c].delete_many({"user_id": uid})
    print("dropped", uid)
