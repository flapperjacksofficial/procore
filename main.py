from pathlib import Path
import sys
import threading
import json
import hashlib
import secrets
import getpass
import urllib.request
import urllib.error 
import tempfile
import filecmp
import os
import shutil
import zipfile
import time
import subprocess
import stat
import re
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOCAL_DATA = BASE_DIR / "local_data.json"

UPDATE_URL = "https://raw.githubusercontent.com/flapperjacksofficial/procore/main/updatedata.json"

MAX_DOWNLOAD_SIZE = 250 * 1024 * 1024
MAX_EXTRACT_SIZE = 500 * 1024 * 1024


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


def parse_version(version):

    if not isinstance(version, str):
        raise ValueError("Invalid version.")

    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid version format.")

    return tuple(map(int, version.split(".")))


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

        confirmation = getpass.getpass(
            f"Please retype your {name}: "
        )

        if password != confirmation:
            print("Passwords do not match. Try again.")
            continue

        return hash_password(password)
    
def validate_update_metadata(update_data):

    if not isinstance(update_data, dict):
        raise ValueError("Invalid update metadata.")

    if update_data.get("product") != "ProCore":
        raise ValueError("Invalid product.")

    version = update_data.get("version")
    parse_version(version)

    download_url = update_data.get("download_url")
    expected_hash = update_data.get("sha256")

    if not isinstance(download_url, str):
        raise ValueError("Invalid update download URL.")
   
    try:
        parsed_url = urlparse(download_url)
        parsed_port = parsed_url.port
    except ValueError as error:
        raise ValueError(
            "Malformed update download URL."
        ) from error

    expected_path = (
        f"/flapperjacksofficial/procore/releases/download/"
        f"v{version}/ProCore-{version}.zip"
    )

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "github.com"
        or parsed_url is not None
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.path != expected_path
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise ValueError("Invalid update download URL.")

    if not isinstance(expected_hash, str) or not re.fullmatch(
        r"[a-fA-F0-9]{64}", expected_hash
    ):
        raise ValueError("Invalid update checksum.")

    return True



def check_for_updates():

    try:
        request = urllib.request.Request(
            UPDATE_URL,
            headers={"User-Agent": "ProCore-Updater"}
        )

        with urllib.request.urlopen(request, timeout=5) as response:
            update_data = json.loads(
                response.read().decode("utf-8")
            )

        validate_update_metadata(update_data)

        if update_data.get("product") != "ProCore":
            print("Update check failed: Invalid product.")
            return None

        current_version = get_current_version()
        latest_version = update_data.get("version")

        current = parse_version(current_version)
        latest = parse_version(latest_version)

        if latest <= current:
            print("ProCore is up to date.")
            return None

        print()
        print("A ProCore update is available!")
        print(f"Current version: {current_version}")
        print(f"Latest version: {latest_version}")
        print()

        answer = input("Would you like to install this update? (y/n): ")

        if answer.lower() != "y":
            print("Update skipped.")
            return None

        return update_data

    except (urllib.error.URLError, TimeoutError, OSError):
        print("Update check skipped: No network connection.")

    except (ValueError, json.JSONDecodeError):
        print("Update check failed: Invalid update information.")

    return None


def download_update(update_data):

    download_url = update_data.get("download_url")
    expected_hash = update_data.get("sha256")
    if not isinstance(download_url, str):
        raise ValueError("Invalid update download URL.")
    parsed_url = urlparse(download_url)

    if (
    parsed_url.scheme != "https"
    or parsed_url.hostname != "github.com"
    or parsed_url.port is not None
    or parsed_url.username is not None
    or parsed_url.password is not None
    or parsed_url.path != (
        f"/flapperjacksofficial/procore/releases/download/"
        f"v{update_data.get('version')}/"
        f"ProCore-{update_data.get('version')}.zip"
    )
    or parsed_url.query
    or parsed_url.fragment
    ):
        raise ValueError("Invalid update download URL.")

    if not isinstance(expected_hash, str) or not re.fullmatch(
        r"[a-fA-F0-9]{64}", expected_hash
    ):
        raise ValueError("Invalid update checksum.")

    print("Downloading ProCore update...")

    temporary_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".zip"
    )

    zip_path = Path(temporary_file.name)
    temporary_file.close()

    try:

        request = urllib.request.Request(
            download_url,
            headers={"User-Agent": "ProCore-Updater"}
        )

        total_size = 0
        digest = hashlib.sha256()

        with urllib.request.urlopen(request, timeout=30) as response:

            with open(zip_path, "wb") as file:

                while True:

                    chunk = response.read(1024 * 1024)

                    if not chunk:
                        break

                    total_size += len(chunk)

                    if total_size > MAX_DOWNLOAD_SIZE:
                        raise ValueError("Update download is too large.")

                    digest.update(chunk)
                    file.write(chunk)

        actual_hash = digest.hexdigest()

        if not secrets.compare_digest(
            actual_hash.lower(),
            expected_hash.lower()
        ):
            raise ValueError("Update checksum verification failed.")
        print("Validating update package...")

        
        print("Validating update package...")

        with zipfile.ZipFile(zip_path, "r") as archive:

            if archive.testzip() is not None:
                raise ValueError("Update ZIP is corrupted.")

            package_files = {
                member.filename
                for member in archive.infolist()
                if not member.is_dir()
            }

            required_files = {
                "main.py",
                "updatedata.json"
            }

            if not required_files.issubset(package_files):
                raise ValueError(
                    "Update package is missing required files."
                )

            package_data = json.loads(
                archive.read("updatedata.json").decode("utf-8")
            )
            if not isinstance(package_data, dict):
                raise ValueError("Update package metadata has to be a JSON file.")
            if (
                package_data.get("product") != "ProCore"
                or package_data.get("version") != update_data.get("version")
            ):
                raise ValueError(
                    "Update package version does not match release metadata."
                )

            parse_version(package_data.get("version"))

        print("Update verified successfully.")

        return zip_path

        

    except Exception:
        zip_path.unlink(missing_ok=True)
        raise


def install_update(zip_path, parent_pid):

    backup_dir = (
        BASE_DIR / ".procore_backups" /
        (time.strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}")
    )

    staging_dir = Path(
        tempfile.mkdtemp(prefix="procore_staging_")
    )

    protected_files = {
        "local_data.json",
        "processes/process.json"
    }

    installed = []
    parent_closed = False
    installation_started = False
    restart_allowed = True

    try:

        print("Waiting for ProCore to close...")

        parent_pid = int(parent_pid)

        for _ in range(60):

            try:
                os.kill(parent_pid, 0)
                time.sleep(0.5)

            except ProcessLookupError:
                parent_closed = True
                break

            except PermissionError:
                time.sleep(0.5)

        if not parent_closed:
            raise RuntimeError("ProCore did not close in time.")

        print("Preparing update...")

        with zipfile.ZipFile(zip_path, "r") as archive:

            members = archive.infolist()
            total_size = 0
            seen_paths = set()

            package_files = {
                member.filename
                for member in members
                if not member.is_dir()
            }

            required_files = {
                "main.py",
                "updatedata.json"
            }

            if not required_files.issubset(package_files):
                raise ValueError(
                    "Update package is missing required files."
                )

            for member in members:

                filename = member.filename

                if (
                    not filename
                    or filename.startswith("/")
                    or "\\" in filename
                    or "\x00" in filename
                ):
                    raise ValueError("Invalid package path.")

                relative_path = Path(filename)

                if (
                    relative_path.is_absolute()
                    or ".." in relative_path.parts
                    or ":" in filename
                ):
                    raise ValueError("Unsafe path detected.")

                if member.is_dir():
                    continue

                mode = member.external_attr >> 16

                if stat.S_ISLNK(mode):
                    raise ValueError(
                        "Symbolic links are not allowed."
                    )

                relative_name = relative_path.as_posix()

                if relative_name in seen_paths:
                    raise ValueError(
                        "Duplicate file in update package."
                    )

                seen_paths.add(relative_name)

                total_size += member.file_size

                if total_size > MAX_EXTRACT_SIZE:
                    raise ValueError("Update package is too large.")

                destination = (
                    staging_dir / relative_path
                ).resolve()

                if not destination.is_relative_to(
                    staging_dir.resolve()
                ):
                    raise ValueError("Unsafe extraction path.")

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                with archive.open(member) as source:
                    with open(destination, "wb") as target:
                        shutil.copyfileobj(source, target)

        print("Creating backup...")

        backup_dir.mkdir(parents=True, exist_ok=True)

        staged_files = [
            path for path in staging_dir.rglob("*")
            if path.is_file()
        ]

        for staged_file in staged_files:

            relative_path = staged_file.relative_to(staging_dir)
            relative_name = relative_path.as_posix()

            if relative_name in protected_files:
                continue

            destination = BASE_DIR / relative_path

            if destination.exists():

                if not destination.is_file():
                    raise RuntimeError(
                        f"Cannot replace directory: {relative_name}"
                    )

                backup_path = backup_dir / relative_path

                backup_path.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                shutil.copy2(destination, backup_path)

        print("Installing update...")

        installation_started = True

        for staged_file in staged_files:

            relative_path = staged_file.relative_to(staging_dir)
            relative_name = relative_path.as_posix()

            if relative_name in protected_files:
                continue

            destination = BASE_DIR / relative_path

            destination.parent.mkdir(
                parents=True,
                exist_ok=True
            )
            installed.append(relative_path)
            shutil.copy2(staged_file, destination)

        print("Verifying installed version...")

        staged_metadata = json.loads(
            (staging_dir / "updatedata.json").read_text(
                encoding="utf-8"
            )
        )

        installed_metadata = json.loads(
            (BASE_DIR / "updatedata.json").read_text(
                encoding="utf-8"
            )
        )

        expected_version = staged_metadata.get("version")

        parse_version(expected_version)

        if staged_metadata.get("product") != "ProCore":
            raise ValueError("Invalid package product.")

        if installed_metadata.get("version") != expected_version:
            raise RuntimeError(
                "Installed version does not match update package."
            )

        print(
            f"Verified ProCore version {expected_version}."
        )
        

        print("Update installed successfully!")

    except Exception as error:

        print(f"Installation failed: {error}")

        if installation_started:

            print("Restoring previous installation...")

            for relative_path in reversed(installed):

                destination = BASE_DIR / relative_path
                backup_path = backup_dir / relative_path

                try:

                    if backup_path.exists():
                        shutil.copy2(backup_path, destination)
                        if not filecmp.cmp(backup_path, destination, shallow=False):
                            raise OSError(
                                f"Rollback verification failed: {relative_path}"
                            )
                        
                    else:
                        destination.unlink(missing_ok=True)

                except OSError as rollback_error:

                    restart_allowed = False

                    print(
                        f"ROLLBACK ERROR: {relative_path}: "
                        f"{rollback_error}"
                    )

            if restart_allowed:
                print("Previous installation restored.")
            else:
                print(
                    "Rollback was incomplete. "
                    "Manual recovery is required."
                )

    finally:

        shutil.rmtree(staging_dir, ignore_errors=True)
        Path(zip_path).unlink(missing_ok=True)

    if not parent_closed:
        print("Installer stopped because ProCore did not close.")
        sys.exit(1)

    if not restart_allowed:
        print("ProCore will not restart because recovery was incomplete.")
        sys.exit(1)

    print("Restarting ProCore...")

    subprocess.Popen(
        [sys.executable, str(BASE_DIR / "main.py")],
        cwd=str(BASE_DIR),
        start_new_session=True
    )

    sys.exit(0)


def start_update_installer(zip_path):

    installer = subprocess.Popen(
        [
            sys.executable,
            str(BASE_DIR / "main.py"),
            "--install-update",
            str(zip_path),
            str(os.getpid())
        ],
        cwd=str(BASE_DIR),
        start_new_session=True
    )

    print("Starting ProCore installer...")

    sys.exit(0)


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
    print(
        "Any new configurations added to this program "
        "will be changeable via the settings menu."
    )
    print()

    return data


def main():

    settings = setup()

    if settings.get("automatic_updates", True):

        print("Checking for ProCore updates...")

        update_data = check_for_updates()

        if update_data:

            try:
                zip_path = download_update(update_data)
                start_update_installer(zip_path)

            except Exception as error:
                print(f"Update failed: {error}")
                print("Continuing with the installed version.")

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

    if len(sys.argv) == 4 and sys.argv[1] == "--install-update":

        install_update(
            sys.argv[2],
            sys.argv[3]
        )

    else:
        main()