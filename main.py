
from pathlib import Path
import sys
import threading
import json
import hashlib
import secrets
import getpass

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOCAL_DATA = BASE_DIR / "local_data.json"


def hash_password(password, salt=None):
    if salt is None:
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


def verify_password(password, saved_data):
    salt = bytes.fromhex(saved_data["salt"])
    expected_hash = saved_data["hash"]

    actual_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        600000
    )

    return secrets.compare_digest(actual_hash.hex(), expected_hash)


def ask_password(name):
    while True:
        password = getpass.getpass(f"{name}: ")

        if not password:
            print("Password cannot be empty.")
            continue

        confirmation = getpass.getpass(f"Please retype your {name}: ")

        if password != confirmation:
            print("Passwords do not match. Try again.")
            continue

        return hash_password(password)


def setup():
    if LOCAL_DATA.exists():
        try:
            with open(LOCAL_DATA, "r") as file:
                data = json.load(file)

            if data.get("setup_complete") is True:
                if not data.get("session_secret"):
                    data["session_secret"] = secrets.token_hex(32)

                    with open(LOCAL_DATA, "w") as file:
                        json.dump(data, file, indent=4)

                return data

        except (json.JSONDecodeError, OSError):
            print("ERROR: local_data.json could not be read.")
            sys.exit(1)

    print()
    print("Welcome to ProCore!")
    print("Let's set up a few things.")
    print()

    dashboard_password = ask_password("Web Dashboard password")
    print()
    command_password = ask_password("Command line password")

    data = {
        "setup_complete": True,
        "dashboard_password": dashboard_password,
        "command_line_password": command_password,
        "session_secret": secrets.token_hex(32)
    }

    temporary_file = LOCAL_DATA.with_suffix(".tmp")

    with open(temporary_file, "w") as file:
        json.dump(data, file, indent=4)

    temporary_file.replace(LOCAL_DATA)

    print()
    print("You're all set!")
    print("Any new configurations added to this program will be changeable via the settings menu.")
    print()

    return data


def main():
    setup()

    sys.path.insert(0, str(SRC_DIR))

    import hostmanager
    import SFTPManager
    from webserver import app

    print("Starting ProCore...")

    SFTPManager.initialize()

    tcp_thread = threading.Thread(
        target=hostmanager.main,
        daemon=True
    )

    tcp_thread.start()

    print("ProCore TCP server starting.")
    print("ProCore dashboard starting on port 8080.")

    app.run(
        host="0.0.0.0",
        port=8080,
        debug=False
    )


if __name__ == "__main__":
    main()
