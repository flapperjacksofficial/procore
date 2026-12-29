from pathlib import Path
import sys
import threading
import json
import hashlib
import secrets
import getpass
import http.client
import urllib.request
import tempfile
import os
import shutil
import zipfile
import time
import subprocess
import stat
import re
import unicodedata

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOCAL_DATA = BASE_DIR / "local_data.json"

UPDATE_URL = "https://raw.githubusercontent.com/flapperjacksofficial/procore/main/updatedata.json"
RELEASE_URL = "https://github.com/flapperjacksofficial/procore/releases/download"

MAX_DOWNLOAD_SIZE = 250 * 1024 * 1024
MAX_EXTRACT_SIZE = 500 * 1024 * 1024
MAX_METADATA_SIZE = 1024 * 1024
MAX_PACKAGE_MEMBERS = 10000

REQUIRED_FILES = {
    "main.py",
    "updatedata.json"
}

# Local data that an update must never replace. Entries are lowercase and
# cover everything below them, so "processes" includes process.json.
PROTECTED_PATHS = {
    "local_data.json",
    "processes",
    "logs",
    "transfers",
    "src/certificates",
    ".procore_backups"
}

WINDOWS_DEVICE_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10))
}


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

    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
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


def release_download_url(version):

    return f"{RELEASE_URL}/v{version}/ProCore-{version}.zip"


def validate_update_metadata(update_data):

    if not isinstance(update_data, dict):
        raise ValueError("Invalid update metadata.")

    if update_data.get("product") != "ProCore":
        raise ValueError("Invalid product.")

    version = update_data.get("version")
    parse_version(version)

    channel = update_data.get("channel")

    if not isinstance(channel, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}", channel
    ):
        raise ValueError("Invalid update channel.")

    if update_data.get("download_url") != release_download_url(version):
        raise ValueError("Invalid update download URL.")

    expected_hash = update_data.get("sha256")

    if not isinstance(expected_hash, str) or not re.fullmatch(
        r"[a-fA-F0-9]{64}", expected_hash
    ):
        raise ValueError("Invalid update checksum.")

    return True


def path_key(name):

    # Windows and macOS treat these spellings as the same file.
    return unicodedata.normalize("NFC", name).casefold()


def is_protected(name):

    key = path_key(name)

    return any(
        key == protected or key.startswith(protected + "/")
        for protected in PROTECTED_PATHS
    )


def validate_package_path(filename):

    if (
        not filename
        or "\\" in filename
        or ":" in filename
        or any(ord(character) < 32 for character in filename)
    ):
        raise ValueError("Invalid package path.")

    name = filename[:-1] if filename.endswith("/") else filename

    for part in name.split("/"):

        if part in ("", ".", ".."):
            raise ValueError("Unsafe path detected.")

        # Windows drops trailing dots and spaces and reserves device names,
        # so these could end up writing to a different file.
        if (
            part != part.rstrip(". ")
            or part.split(".")[0].rstrip().upper() in WINDOWS_DEVICE_NAMES
        ):
            raise ValueError("Unsafe path detected.")

    return name


def check_package_members(archive):

    members = archive.infolist()

    if len(members) > MAX_PACKAGE_MEMBERS:
        raise ValueError("Update package contains too many files.")

    package_files = {}
    seen_files = set()
    seen_directories = set()
    total_size = 0

    for member in members:

        # zipfile rewrites some unsafe names, so check the original one.
        name = validate_package_path(member.orig_filename)

        if member.filename != member.orig_filename:
            raise ValueError("Invalid package path.")

        if member.flag_bits & 0x1:
            raise ValueError("Encrypted packages are not allowed.")

        file_type = stat.S_IFMT(member.external_attr >> 16)

        if file_type == stat.S_IFLNK:
            raise ValueError("Symbolic links are not allowed.")

        expected_type = stat.S_IFDIR if member.is_dir() else stat.S_IFREG

        if file_type not in (0, expected_type):
            raise ValueError("Unsupported file type in update package.")

        key = path_key(name)
        parts = key.split("/")

        for index in range(1, len(parts)):
            seen_directories.add("/".join(parts[:index]))

        if member.is_dir():
            seen_directories.add(key)
            continue

        if key in seen_files:
            raise ValueError("Duplicate file in update package.")

        seen_files.add(key)
        package_files[name] = member

        total_size += member.file_size

        if total_size > MAX_EXTRACT_SIZE:
            raise ValueError("Update package is too large.")

    if seen_files & seen_directories:
        raise ValueError("Update package uses a path as a file and a folder.")

    if not REQUIRED_FILES.issubset(package_files):
        raise ValueError("Update package is missing required files.")

    return package_files


def read_package_member(archive, member, size_limit, target=None):

    # Count the bytes that really come out. The size in the ZIP can be forged.
    size = 0
    digest = hashlib.sha256()

    with archive.open(member) as source:

        while True:

            chunk = source.read(1024 * 1024)

            if not chunk:
                break

            size += len(chunk)

            if size > size_limit:
                raise ValueError("Update package is too large.")

            digest.update(chunk)

            if target is not None:
                target.write(chunk)

    if size != member.file_size:
        raise ValueError("Update package has an incorrect file size.")

    return size, digest.hexdigest()


def validate_update_package(zip_path, update_data):

    with zipfile.ZipFile(zip_path, "r") as archive:

        package_files = check_package_members(archive)
        remaining_size = MAX_EXTRACT_SIZE

        # Reading each file to the end also checks its CRC.
        for member in package_files.values():
            size, _ = read_package_member(archive, member, remaining_size)
            remaining_size -= size

        metadata_member = package_files["updatedata.json"]

        if metadata_member.file_size > MAX_METADATA_SIZE:
            raise ValueError("Update package metadata is too large.")

        package_data = json.loads(
            archive.read(metadata_member).decode("utf-8")
        )

    if not isinstance(package_data, dict):
        raise ValueError("Update package metadata has to be a JSON object.")

    for field in ("product", "version", "channel"):

        if package_data.get(field) != update_data.get(field):
            raise ValueError(
                f"Update package {field} does not match release metadata."
            )

    return True


def extract_package(zip_path, staging_dir):

    staged_files = {}
    remaining_size = MAX_EXTRACT_SIZE
    staging_root = staging_dir.resolve()

    with zipfile.ZipFile(zip_path, "r") as archive:

        for name, member in check_package_members(archive).items():

            destination = (staging_root / name).resolve()

            if not destination.is_relative_to(staging_root):
                raise ValueError("Unsafe extraction path.")

            destination.parent.mkdir(parents=True, exist_ok=True)

            with open(destination, "xb") as target:
                size, file_hash = read_package_member(
                    archive, member, remaining_size, target
                )

            remaining_size -= size
            staged_files[name] = file_hash

    return staged_files


def hash_file(path):

    digest = hashlib.sha256()

    with open(path, "rb") as file:

        while True:

            chunk = file.read(1024 * 1024)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


def check_for_updates():

    try:
        request = urllib.request.Request(
            UPDATE_URL,
            headers={"User-Agent": "ProCore-Updater"}
        )

        with urllib.request.urlopen(request, timeout=5) as response:
            content = response.read(MAX_METADATA_SIZE + 1)

        if len(content) > MAX_METADATA_SIZE:
            raise ValueError("Update metadata is too large.")

        update_data = json.loads(content.decode("utf-8"))

        validate_update_metadata(update_data)

        current_version = get_current_version()
        latest_version = update_data.get("version")

        current = parse_version(current_version)
        latest = parse_version(latest_version)

    except (OSError, http.client.HTTPException):
        print("Update check skipped: No network connection.")
        return None

    except ValueError:
        print("Update check failed: Invalid update information.")
        return None

    if latest <= current:
        print("ProCore is up to date.")
        return None

    print()
    print("A ProCore update is available!")
    print(f"Current version: {current_version}")
    print(f"Latest version: {latest_version}")
    print()

    try:
        answer = input("Would you like to install this update? (y/n): ")

    except (EOFError, OSError):
        # Services and restarted copies have no terminal to answer from.
        print()
        print("Update skipped: No terminal is available to confirm it.")
        return None

    if answer.strip().lower() != "y":
        print("Update skipped.")
        return None

    return update_data


def download_update(update_data):

    validate_update_metadata(update_data)

    print("Downloading ProCore update...")

    temporary_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".zip"
    )

    zip_path = Path(temporary_file.name)
    temporary_file.close()

    try:

        request = urllib.request.Request(
            update_data["download_url"],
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

        if not secrets.compare_digest(
            digest.hexdigest(),
            update_data["sha256"].lower()
        ):
            raise ValueError("Update checksum verification failed.")

        print("Validating update package...")

        validate_update_package(zip_path, update_data)

        print("Update verified successfully.")

        return zip_path

    except BaseException:
        zip_path.unlink(missing_ok=True)
        raise


def process_is_running(process_id):

    if os.name == "nt":

        # os.kill(pid, 0) sends Ctrl+C on Windows instead of checking.
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = (
            wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
        )
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = (
            wintypes.HANDLE, wintypes.DWORD
        )
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

        synchronize = 0x00100000
        access_denied = 5
        wait_timeout = 0x102

        handle = kernel32.OpenProcess(synchronize, False, process_id)

        if not handle:
            return ctypes.get_last_error() == access_denied

        try:
            return kernel32.WaitForSingleObject(handle, 0) == wait_timeout
        finally:
            kernel32.CloseHandle(handle)

    try:
        os.kill(process_id, 0)

    except ProcessLookupError:
        return False

    except PermissionError:
        return True

    return True


def wait_for_process_exit(process_id):

    if process_id <= 0:
        raise ValueError("Invalid ProCore process ID.")

    for _ in range(60):

        if not process_is_running(process_id):
            return True

        time.sleep(0.5)

    return False


def keep_publish_registry(staging_dir, staged_files):

    # Release metadata has no publishing registry. Carry over the local one
    # so that updating a publisher's own copy does not erase it.
    current_data = json.loads(
        (BASE_DIR / "updatedata.json").read_text(encoding="utf-8")
    )

    staged_path = staging_dir / "updatedata.json"
    staged_data = json.loads(staged_path.read_text(encoding="utf-8"))

    if "publish" not in current_data or "publish" in staged_data:
        return

    for field in ("registry_version", "publish"):

        if field in current_data:
            staged_data[field] = current_data[field]

    staged_path.write_text(
        json.dumps(staged_data, indent=4),
        encoding="utf-8"
    )

    staged_files["updatedata.json"] = hash_file(staged_path)


def get_install_path(name):

    parts = name.split("/")
    destination = BASE_DIR

    for index, part in enumerate(parts):

        destination = destination / part

        if destination.is_symlink():
            raise RuntimeError(
                f"Installation path contains a symbolic link: {name}"
            )

        if not destination.exists():
            continue

        if index < len(parts) - 1:

            if not destination.is_dir():
                raise RuntimeError(f"Cannot replace file with folder: {name}")

        elif not destination.is_file():
            raise RuntimeError(f"Cannot replace directory: {name}")

    if not destination.resolve().is_relative_to(BASE_DIR):
        raise RuntimeError(f"Unsafe installation path: {name}")

    return destination


def replace_file(source, destination):

    # Write next to the destination, then swap, so that an interrupted copy
    # never leaves a half-written file in place.
    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=".procore_",
        suffix=".tmp",
        dir=destination.parent
    )

    temporary_path = Path(temporary_name)

    try:

        with open(source, "rb") as source_file:
            with os.fdopen(file_descriptor, "wb") as target_file:
                shutil.copyfileobj(source_file, target_file)
                target_file.flush()
                os.fsync(target_file.fileno())

        shutil.copystat(source, temporary_path)
        os.replace(temporary_path, destination)

    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def create_backup(names, backup_dir):

    # Maps every file that existed before the update to its hash.
    backups = {}

    backup_dir.mkdir(parents=True)

    for name in names:

        destination = get_install_path(name)

        if not destination.exists():
            continue

        original_hash = hash_file(destination)
        backup_path = backup_dir / name

        backup_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(destination, backup_path)

        backups[name] = original_hash

    for name, original_hash in backups.items():

        if hash_file(backup_dir / name) != original_hash:
            raise OSError(f"Backup verification failed: {name}")

    return backups


def restore_backup(installed, created_directories, backups, backup_dir):

    restored = True

    for name in reversed(installed):

        destination = BASE_DIR / name

        try:

            if name in backups:

                if (
                    destination.is_file()
                    and hash_file(destination) == backups[name]
                ):
                    continue

                backup_path = backup_dir / name

                if hash_file(backup_path) != backups[name]:
                    raise OSError("The backup is damaged.")

                replace_file(backup_path, destination)

                if hash_file(destination) != backups[name]:
                    raise OSError("The restored file does not match.")

            else:
                destination.unlink(missing_ok=True)

        except Exception as rollback_error:

            restored = False
            print(f"ROLLBACK ERROR: {name}: {rollback_error}")

    for directory in reversed(created_directories):

        try:
            directory.rmdir()
        except OSError:
            # Not empty or already gone. An extra folder is harmless.
            pass

    return restored


def install_update(zip_path, parent_pid, expected_hash):

    backup_dir = (
        BASE_DIR / ".procore_backups" /
        (time.strftime("%Y%m%d_%H%M%S") + f"_{os.getpid()}")
    )

    staging_dir = Path(
        tempfile.mkdtemp(prefix="procore_staging_")
    )

    installed = []
    created_directories = []
    backups = {}
    parent_closed = False
    restart_allowed = True

    try:

        print("Waiting for ProCore to close...")

        parent_closed = wait_for_process_exit(int(parent_pid))

        if not parent_closed:
            raise RuntimeError("ProCore did not close in time.")

        print("Preparing update...")

        # The file sat in a temporary folder since it was first checked.
        if not secrets.compare_digest(
            hash_file(zip_path),
            expected_hash.lower()
        ):
            raise ValueError("Update checksum verification failed.")

        staged_files = extract_package(zip_path, staging_dir)

        staged_metadata = json.loads(
            (staging_dir / "updatedata.json").read_text(
                encoding="utf-8"
            )
        )

        expected_version = staged_metadata.get("version")

        parse_version(expected_version)

        if staged_metadata.get("product") != "ProCore":
            raise ValueError("Invalid package product.")

        keep_publish_registry(staging_dir, staged_files)

        # The version file goes last. If the computer stops partway, the old
        # version number remains and the update is offered again.
        install_names = sorted(
            (name for name in staged_files if not is_protected(name)),
            key=lambda name: (
                name == "updatedata.json",
                name == "main.py",
                name
            )
        )

        print("Creating backup...")

        backups = create_backup(install_names, backup_dir)

        print("Installing update...")

        for name in install_names:

            destination = get_install_path(name)

            missing_directories = [
                parent for parent in destination.parents
                if parent.is_relative_to(BASE_DIR) and not parent.exists()
            ]

            created_directories.extend(reversed(missing_directories))
            destination.parent.mkdir(parents=True, exist_ok=True)

            installed.append(name)
            replace_file(staging_dir / name, destination)

        print("Verifying installed files...")

        for name in install_names:

            if hash_file(BASE_DIR / name) != staged_files[name]:
                raise RuntimeError(
                    f"Installed file does not match update package: {name}"
                )

        if get_current_version() != expected_version:
            raise RuntimeError(
                "Installed version does not match update package."
            )

        print(
            f"Verified ProCore version {expected_version}."
        )

        print("Update installed successfully!")

    except (Exception, KeyboardInterrupt, SystemExit) as error:

        print(f"Installation failed: {error}")

        if installed or created_directories:

            print("Restoring previous installation...")

            restart_allowed = restore_backup(
                installed,
                created_directories,
                backups,
                backup_dir
            )

            if restart_allowed:
                print("Previous installation restored.")
            else:
                print(
                    "Rollback was incomplete. "
                    "Manual recovery is required."
                )
                print(f"Backup location: {backup_dir}")

    finally:

        shutil.rmtree(staging_dir, ignore_errors=True)

        try:
            Path(zip_path).unlink(missing_ok=True)
        except OSError as error:
            print(f"Could not remove the downloaded package: {error}")

    if not parent_closed:
        print("Installer stopped because ProCore did not close.")
        sys.exit(1)

    if not restart_allowed:
        print("ProCore will not restart because recovery was incomplete.")
        sys.exit(1)

    print("Restarting ProCore...")

    # After a failed update, the same question would keep ProCore offline
    # until someone answers it. The next normal start checks again.
    subprocess.Popen(
        [
            sys.executable,
            str(BASE_DIR / "main.py"),
            "--skip-update-check"
        ],
        cwd=str(BASE_DIR),
        start_new_session=True
    )

    sys.exit(0)


def start_update_installer(zip_path, expected_hash):

    try:
        subprocess.Popen(
            [
                sys.executable,
                str(BASE_DIR / "main.py"),
                "--install-update",
                str(zip_path),
                str(os.getpid()),
                expected_hash
            ],
            cwd=str(BASE_DIR),
            start_new_session=True
        )

    except OSError:
        Path(zip_path).unlink(missing_ok=True)
        raise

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

    if "--skip-update-check" in sys.argv[1:]:
        print("Skipping the update check for this start.")

    elif settings.get("automatic_updates", True):

        print("Checking for ProCore updates...")

        update_data = check_for_updates()

        if update_data:

            try:
                zip_path = download_update(update_data)
                start_update_installer(zip_path, update_data["sha256"])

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

    if len(sys.argv) == 5 and sys.argv[1] == "--install-update":

        install_update(
            sys.argv[2],
            sys.argv[3],
            sys.argv[4]
        )

    else:
        main()