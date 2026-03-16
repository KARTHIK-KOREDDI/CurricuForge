import hashlib
import secrets
import re


def validate_password(password: str) -> tuple[bool, str]:
    if len(password) < 8 or len(password) > 15:
        return False, "Password must be between 8 and 15 characters long."
    if " " in password:
        return False, "Password must not contain any spaces."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least 1 capital letter."
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least 1 number."
    if not re.search(r"[\W_]", password):
        return False, "Password must contain at least 1 special character."
    return True, ""


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}:{h}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split(":", 1)
        return hashlib.sha256(f"{salt}{password}".encode()).hexdigest() == h
    except Exception:
        return False
