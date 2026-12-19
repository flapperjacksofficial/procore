
import json
import hashlib
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL_DATA = BASE_DIR / "local_data.json"


def load_settings():
    if not LOCAL_DATA.exists():
        raise RuntimeError("ProCore has not been set up yet.")

    with open(LOCAL_DATA, "r") as file:
        data = json.load(file)

    if not data.get("setup_complete"):
        raise RuntimeError("ProCore setup is incomplete.")

    return data


def verify_password(password, setting_name):
    data = load_settings()
    saved = data.get(setting_name)

    if not saved:
        return False

    salt = bytes.fromhex(saved["salt"])

    actual_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        600000
    )

    return secrets.compare_digest(
        actual_hash.hex(),
        saved["hash"]
    )
