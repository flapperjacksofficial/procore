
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
def hash_password(password):
    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        600000
    )

    return {
        "salt": salt.hex(),
        "hash": password_hash.hex()
    }


def save_settings(data):
    temporary_file = LOCAL_DATA.with_suffix(".tmp")

    with open(temporary_file, "w") as file:
        json.dump(data, file, indent=4)

    temporary_file.replace(LOCAL_DATA)


def change_password(setting_name, new_password):
    if setting_name not in (
        "dashboard_password",
        "command_line_password"
    ):
        raise ValueError("Invalid password setting.")

    data = load_settings()
    data[setting_name] = hash_password(new_password)

    if setting_name == "dashboard_password":
        data["session_secret"] = secrets.token_hex(32)

    save_settings(data)


def updates_enabled():
    return load_settings().get("automatic_updates", True)


def set_updates_enabled(enabled):
    data = load_settings()
    data["automatic_updates"] = bool(enabled)
    save_settings(data)