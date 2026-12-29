
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
from urllib.parse import quote
import json
import shutil
import stat
import sys
import tempfile
import zipfile


GITHUB_OWNER = "flapperjacksofficial"
GITHUB_REPO = "procore"

API_ROOT = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}"

INSTALLER_DIR = Path(__file__).resolve().parent
INSTALL_DIR = INSTALLER_DIR / "procore"

PROTECTED_PATHS = {
    "local_data.json",
    "processes",
    "logs",
    "transfers",
    "src/certificates",
    "src/local_settings.py"
}

# Kept when present, but ProCore cannot start without them.
INSTALL_IF_MISSING = {
    "src/local_settings.py"
}

IGNORED_NAMES = {
    ".git",
    "__pycache__",
    ".DS_Store",
    "Thumbs.db"
}


def github_request(url):
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "ProCore-Installer"
        }
    )

    with urlopen(request, timeout=45) as response:
        return response.read()


def is_protected(relative_path):
    path = relative_path.as_posix()

    if path in INSTALL_IF_MISSING and not (INSTALL_DIR / path).exists():
        return False

    for protected in PROTECTED_PATHS:
        if path == protected or path.startswith(protected + "/"):
            return True

    return False


def install_repository():

    print("Connecting to GitHub...")

    repository_data = json.loads(
        github_request(API_ROOT).decode("utf-8")
    )

    branch = repository_data["default_branch"]

    print(f"Default branch: {branch}")
    print("Finding latest commit...")

    commit_url = f"{API_ROOT}/commits/{quote(branch, safe='')}"

    commit_data = json.loads(
        github_request(commit_url).decode("utf-8")
    )

    latest_commit = commit_data["sha"]

    print(f"Latest commit: {latest_commit}")
    print("Downloading ProCore...")

    archive_url = f"{API_ROOT}/zipball/{latest_commit}"
    archive_data = github_request(archive_url)

    INSTALL_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="procore-") as temporary:

        temporary = Path(temporary)
        archive_path = temporary / "procore.zip"

        archive_path.write_bytes(archive_data)

        with zipfile.ZipFile(archive_path, "r") as archive:

            members = archive.infolist()

            if not members:
                raise ValueError("The GitHub archive is empty.")

            roots = {
                PurePosixPath(item.filename).parts[0]
                for item in members
                if PurePosixPath(item.filename).parts
            }

            if len(roots) != 1:
                raise ValueError("Unexpected GitHub archive structure.")

            root = next(iter(roots))

            print("Installing project files...")

            installed_count = 0

            for item in members:

                archive_path_parts = PurePosixPath(item.filename)

                if len(archive_path_parts.parts) <= 1:
                    continue

                if archive_path_parts.parts[0] != root:
                    continue

                relative_parts = archive_path_parts.parts[1:]
                relative_path = Path(*relative_parts)

                if not relative_parts:
                    continue

                if (
                    archive_path_parts.is_absolute()
                    or ".." in relative_parts
                    or relative_path.is_absolute()
                ):
                    raise ValueError("Unsafe path found in archive.")

                if any(part in IGNORED_NAMES for part in relative_parts):
                    continue

                if is_protected(relative_path):
                    continue

                if item.is_dir():
                    continue

                unix_mode = item.external_attr >> 16

                if stat.S_ISLNK(unix_mode):
                    continue

                destination = INSTALL_DIR / relative_path

                try:
                    destination.resolve().relative_to(
                        INSTALL_DIR.resolve()
                    )
                except ValueError:
                    raise ValueError("Unsafe installation path.")

                current = INSTALL_DIR

                for part in relative_parts:
                    current = current / part

                    if current.is_symlink():
                        raise ValueError(
                            "Installation path contains a symbolic link."
                        )

                if destination.is_symlink():
                    raise ValueError("Destination is a symbolic link.")

                destination.parent.mkdir(parents=True, exist_ok=True)

                with archive.open(item, "r") as source:
                    with open(destination, "wb") as target:
                        shutil.copyfileobj(source, target)

                installed_count += 1

    # Create an empty process registry for new installations.
    # Existing process registries are preserved.

    processes_directory = INSTALL_DIR / "processes"
    process_file = processes_directory / "process.json"

    processes_directory.mkdir(parents=True, exist_ok=True)

    if not process_file.exists():

        process_data = {
            "registry_version": 1,
            "processes": {}
        }

        with open(process_file, "w", encoding="utf-8") as file:
            json.dump(process_data, file, indent=4)

        print("Created empty process registry.")

    print("--------------------------------")
    print("INSTALLATION SUCCESSFUL!")
    print(f"Latest commit: {latest_commit}")
    print(f"Files installed: {installed_count}")
    print(f"Location: {INSTALL_DIR}")
    print("--------------------------------")


print("Welcome to the ProCore installer!")
print("This installer downloads the latest GitHub commit.")
print(f"Installation location: {INSTALL_DIR}")

if INSTALL_DIR.exists():
    print("An existing installation was found.")
    print("Application files will be updated.")
    print("Protected user data will be preserved.")

if input("Continue (Y/N)? ").strip().lower() not in ("y", "yes"):
    print("Installation cancelled.")
    sys.exit(0)

try:
    install_repository()

except Exception as error:
    print("--------------------------------")
    print("INSTALLATION FAILED!")
    print(f"Reason: {error}")
    print("--------------------------------")
    sys.exit(1)
