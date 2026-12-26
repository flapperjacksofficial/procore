
import os
import subprocess
import sys
import threading
import hashlib
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSES_DIR = BASE_DIR / "processes"

ENVIRONMENT_STATES = {
    "READY",
    "PREPARING",
    "ISOLATED",
    "RECONNECTING",
    "ERROR"
}


class EnvironmentManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.environments = {}

    def get_environment_path(self, process_id):
        if not process_id or not process_id.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Invalid process ID")

        return PROCESSES_DIR / process_id / ".venv"

    def get_python_path(self, process_id):
        environment_path = self.get_environment_path(process_id)

        if os.name == "nt":
            return environment_path / "Scripts" / "python.exe"

        return environment_path / "bin" / "python"

    def environment_exists(self, process_id):
        return self.get_python_path(process_id).is_file()

    def install_requirements(self, process_id):
        python_path = self.create_environment(process_id)

        requirements_file = (
            PROCESSES_DIR / process_id / "requirements.txt"
        )

        if not requirements_file.is_file():
            return "NO_REQUIREMENTS"

        requirements_data = requirements_file.read_bytes()
        requirements_hash = hashlib.sha256(
            requirements_data
        ).hexdigest()

        hash_file = (
            PROCESSES_DIR / process_id / ".requirements_hash"
        )

        if hash_file.is_file():
            previous_hash = hash_file.read_text(
                encoding="utf-8"
            ).strip()

            if previous_hash == requirements_hash:
                return "UP_TO_DATE"

        result = subprocess.run(
            [
                str(python_path),
                "-m",
                "pip",
                "install",
                "-r",
                str(requirements_file)
            ],
            capture_output=True,
            text=True,
            timeout=600
        )

        if result.returncode != 0:
            self.set_environment_status(process_id, "ERROR")

            raise RuntimeError(
                result.stderr.strip()
                or "Environment creation failed."
            )
        hash_file.write_text(
            requirements_hash,
            encoding="utf-8"
        )

        return "INSTALLED"

    def create_environment(self, process_id):
        with self.lock:
            environment_path = self.get_environment_path(process_id)
            python_path = self.get_python_path(process_id)

            if python_path.is_file():
                status = self.get_environment_status(process_id)

                self.environments.setdefault(process_id, {}).update({
                    "path": str(environment_path),
                    "python": str(python_path),
                    "status": status
                })

                return python_path

            self.set_environment_status(process_id, "PREPARING")

            environment_path.parent.mkdir(
                parents=True,
                exist_ok=True
                )

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "venv",
                    str(environment_path)
                ],
                capture_output=True,
                text=True,
                timeout=180
            )

            if result.returncode != 0:
                raise RuntimeError(
                    result.stderr.strip()
                    or "Environment creation failed."
                )

            if not python_path.is_file():
                self.set_environment_status(process_id, "ERROR")

                raise RuntimeError(
                    "Environment was created, but Python is missing."
                )

            self.environments[process_id] = {
                "path": str(environment_path),
                "python": str(python_path),
                "status": "READY"
            }

            return python_path

    def get_environment_status(self, process_id):
        with self.lock:
            python_path = self.get_python_path(process_id)

            if not python_path.is_file():
                return "NOT_CREATED"

            state_path = self.get_state_path(process_id)

            if state_path.is_file():
                try:
                    with open(state_path, "r", encoding="utf-8") as file:
                        state_data = json.load(file)

                    status = state_data.get("status")

                    if status in ENVIRONMENT_STATES:
                        self.environments.setdefault(
                            process_id, {}
                        )["status"] = status

                        return status

                except (json.JSONDecodeError, OSError):
                    pass

            return "READY"

    def get_environment_info(self, process_id):
        with self.lock:
            environment_path = self.get_environment_path(process_id)
            python_path = self.get_python_path(process_id)

            return {
                "process_id": process_id,
                "path": str(environment_path),
                "python": str(python_path),
                "exists": python_path.is_file(),
                "status": self.get_environment_status(process_id)
            }

    def launch_process(self, process_id, entry_point, cwd=None):
        python_path = self.create_environment(process_id)

        entry_point = Path(entry_point).resolve()

        if not entry_point.is_file():
            raise FileNotFoundError(
                f"Entry point not found: {entry_point}"
            )

        working_directory = (
            Path(cwd).resolve()
            if cwd
            else entry_point.parent
        )

        return subprocess.Popen(
            [
                str(python_path),
                "-u",
                str(entry_point)
            ],
            cwd=working_directory,
            shell=False
        )
    def get_state_path(self, process_id):
        process_path = self.get_environment_path(process_id).parent
        return process_path / "environment_state.json"


    def set_environment_status(self, process_id, status):
        if status not in ENVIRONMENT_STATES:
            raise ValueError(f"Invalid environment status: {status}")

        state_path = self.get_state_path(process_id)
        state_path.parent.mkdir(parents=True, exist_ok=True)

        with self.lock:
            temporary_path = state_path.with_suffix(".tmp")

            with open(temporary_path, "w", encoding="utf-8") as file:
                json.dump({
                    "process_id": process_id,
                    "status": status
                }, file, indent=4)

            temporary_path.replace(state_path)

            self.environments.setdefault(process_id, {})["status"] = status

        return status