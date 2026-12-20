from pathlib import Path
import sys
import threading
import json
import hashlib
import secrets
import getpass
import urllib.request
import urllib.error

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOCAL_DATA = BASE_DIR / "local_data.json"

def get_current_version():
    version_file = BASE_DIR / "updatedata.json"

    try:
        with open(version_file, "r") as file:
            data = json.load(file)

        version = data.get("version")

        if not version:
            raise ValueError("Missing version")

        return version

    except (OSError, json.JSONDecodeError, ValueError):
        print("ERROR: Could not determine the installed ProCore version.")
        sys.exit(1)
        
UPDATE_URL = "https://raw.githubusercontent.com/flapperjacksofficial/procore/main/updatedata.json"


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


def check_for_updates():

    try:
        request = urllib.request.Request(
            UPDATE_URL,
            headers={"User-Agent": "ProCore-Updater"}
        )

        with urllib.request.urlopen(request, timeout=5) as response:
            update_data = json.loads(response.read().decode("utf-8"))

        if update_data.get("product") != "ProCore":
            print("Update check failed: Invalid product.")
            return

        latest_version = update_data.get("version")

        if not latest_version:
            print("Update check failed: Missing version.")
            return

        current = tuple(map(int, CURRENT_VERSION.split(".")))
        latest = tuple(map(int, latest_version.split(".")))

        if latest > current:
            print()
            print("A ProCore update is available!")
            print(f"Current version: {CURRENT_VERSION}")
            print(f"Latest version: {latest_version}")
            print()

        else:
            print("ProCore is up to date.")

    except (urllib.error.URLError, TimeoutError, OSError):
        print("Update check skipped: No network connection.")

    except (ValueError, json.JSONDecodeError):
        print("Update check failed: Invalid update information.")


def setup():
    if LOCAL_DATA.exists():
        try:
            with open(LOCAL_DATA, "r") as file:
                data = json.load(file)

            if data.get("setup_complete") is True:

                changed = False

                if not data.get("session_secret"):
                    data["session_secret"] = secrets.token_hex(32)
                    changed = True

                if "automatic_updates" not in data:
                    data["automatic_updates"] = True
                    changed = True

                if changed:
                    temporary_file = LOCAL_DATA.with_suffix(".tmp")

                    with open(temporary_file, "w") as file:
                        json.dump(data, file, indent=4)

                    temporary_file.replace(LOCAL_DATA)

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
        "session_secret": secrets.token_hex(32),
        "automatic_updates": True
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
    settings = setup()

    if settings.get("automatic_updates", True):
        print("Checking for ProCore updates...")
        check_for_updates()
    else:
        print("Automatic updates are disabled.")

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