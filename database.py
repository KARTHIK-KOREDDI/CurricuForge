import os
from datetime import datetime
from pymongo import MongoClient, DESCENDING
from bson import ObjectId
from dotenv import load_dotenv

load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), 'venv', '.env'))

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")

_client = None

def _db():
    global _client
    if _client is None:
        _client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
    return _client["curricuforge"]


def _fmt(doc):
    """Convert MongoDB doc to plain dict with 'id' key (string)."""
    if doc is None:
        return None
    doc = dict(doc)
    doc["id"] = str(doc.pop("_id"))
    return doc


def init_db():
    from auth import hash_password
    db = _db()
    db.users.create_index("username", unique=True)
    db.users.create_index("email", unique=True)
    if not db.users.find_one({"username": "admin"}):
        db.users.insert_one({
            "username": "admin",
            "email": "admin@curricuforge.com",
            "password_hash": hash_password("admin123"),
            "role": "admin",
            "created_at": datetime.now().isoformat()
        })


def get_user(username):
    return _fmt(_db().users.find_one({"username": username}))


def register_user(username, email, password_hash, role="student"):
    try:
        _db().users.insert_one({
            "username": username,
            "email": email,
            "password_hash": password_hash,
            "role": role,
            "created_at": datetime.now().isoformat()
        })
        return True, None
    except Exception as e:
        return False, "Username or email already taken."


def get_all_users():
    return [_fmt(u) for u in _db().users.find({}, {"password_hash": 0})
            .sort("created_at", DESCENDING)]


def save_curriculum(user_id, subject, audience, duration, instructions, content):
    result = _db().curricula.insert_one({
        "user_id": user_id,
        "subject": subject,
        "audience": audience,
        "duration": duration,
        "instructions": instructions,
        "content": content,
        "created_at": datetime.now().isoformat()
    })
    return str(result.inserted_id)


def get_user_curricula(user_id):
    return [_fmt(c) for c in
            _db().curricula.find({"user_id": user_id}).sort("created_at", DESCENDING)]


def get_all_curricula():
    db = _db()
    results = []
    for c in db.curricula.find().sort("created_at", DESCENDING):
        d = _fmt(c)
        user = db.users.find_one({"_id": ObjectId(d["user_id"])}) if ObjectId.is_valid(d["user_id"]) else None
        d["username"] = user["username"] if user else "unknown"
        results.append(d)
    return results


def share_curriculum(curriculum_id, shared_by, shared_to_user_id=None):
    db = _db()
    query = {"curriculum_id": curriculum_id, "shared_to_user_id": shared_to_user_id}
    if db.shared_curricula.find_one(query):
        return False  # already shared
    db.shared_curricula.insert_one({**query, "shared_by": shared_by,
                                    "shared_at": datetime.now().isoformat()})
    return True


def get_shared_for_user(user_id):
    db = _db()
    results = []
    seen = set()
    for sc in db.shared_curricula.find(
        {"$or": [{"shared_to_user_id": user_id}, {"shared_to_user_id": None}]}
    ).sort("shared_at", DESCENDING):
        cid = sc["curriculum_id"]
        if cid in seen:
            continue
        seen.add(cid)
        c = db.curricula.find_one({"_id": ObjectId(cid)}) if ObjectId.is_valid(cid) else None
        if not c:
            continue
        d = _fmt(c)
        author = db.users.find_one({"_id": ObjectId(d["user_id"])}) if ObjectId.is_valid(d["user_id"]) else None
        d["author"] = author["username"] if author else "unknown"
        d["scope"] = "All Students" if sc["shared_to_user_id"] is None else "You"
        d["shared_at"] = sc["shared_at"]
        results.append(d)
    return results
