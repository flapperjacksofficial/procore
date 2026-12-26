import json
import os
import pty
import subprocess
import sys
import termios
import threading
import fcntl
import struct
import tty

from collections import deque
from pathlib import Path
from src.environment_manager import EnvironmentManager



BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSES_DIR = BASE_DIR / "processes"
REGISTRY_FILE = PROCESSES_DIR / "process.json"
LOG_DIR = BASE_DIR / "logs"



process_lock = threading.RLock()

OUTPUT_BUFFER_SIZE = 1000

running_processes = {}
environment_manager = EnvironmentManager()


def initialize_registry():

    PROCESSES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if not REGISTRY_FILE.exists():

        default_registry = {
            "registry_version": 1,
            "processes": {}
        }

        with open(REGISTRY_FILE, "w", encoding="utf-8") as file:
            json.dump(default_registry, file, indent=4)

        print("[Process Manager] Created new process.json")

    else:
        print("[Process Manager] Registry found.")

    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


def load_registry():

    try:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError) as error:
        print(f"[Process Manager] Registry error: {error}")
        return None



def get_process_list():

    registry = load_registry()

    if registry is None:
        return []

    return [
        {
            "id": process_id,
            **details
        }
        for process_id, details in registry.get("processes", {}).items()
    ]


def get_process_status(process_id):

    with process_lock:
        process_data = running_processes.get(process_id)

    if process_data is None:
        return "STOPPED"

    if process_data["process"].poll() is None:
        return "RUNNING"

    return "STOPPED"




def read_process_output(process_id, process_data):

    master_fd = process_data["master_fd"]
    log_file = process_data["log_file"]

    try:

        while True:

            try:
                chunk = os.read(master_fd, 4096)

            except OSError:
                # macOS PTYs commonly report EIO when the child closes.
                break

            if not chunk:
                break

            output = chunk.decode("utf-8", errors="replace")

            with process_data["output_condition"]:

                process_data["output_sequence"] += 1
                sequence = process_data["output_sequence"]

                process_data["output_buffer"].append(
                    (sequence, output)
                )

                process_data["output_condition"].notify_all()

            try:
                log_file.write(output)
                log_file.flush()
            except (OSError, ValueError):
                break

    finally:

        try:
            os.close(master_fd)
        except OSError:
            pass

        try:
            log_file.close()
        except (OSError, ValueError):
            pass

        with process_data["output_condition"]:
            process_data["output_condition"].notify_all()

        print(
            f"[Process Manager] Output reader stopped: {process_id}"
        )



def get_process_output(process_id, last_seen=0):

    with process_lock:
        process_data = running_processes.get(process_id)

    if process_data is None:
        return "Process is not being tracked.", last_seen

    with process_data["output_condition"]:

        buffer = list(process_data["output_buffer"])

        if not buffer:
            return "", last_seen

        oldest_sequence = buffer[0][0]
        latest_sequence = buffer[-1][0]

        output = ""

        if last_seen < oldest_sequence - 1:
            output += (
                "\r\n[Some older live output was trimmed. "
                "Check the saved log for the complete output.]\r\n"
            )

        output += "".join(
            chunk
            for sequence, chunk in buffer
            if sequence > last_seen
        )

        return output, latest_sequence



def send_process_input(process_id, command):

    with process_lock:
        process_data = running_processes.get(process_id)

    if process_data is None:
        return "Process is not being tracked."

    process = process_data["process"]

    if process.poll() is not None:
        return "Process is not running."

    try:

        with process_data["input_lock"]:

            os.write(
                process_data["master_fd"],
                command.encode("utf-8")
            )

        return "Input sent."

    except (BrokenPipeError, OSError, ValueError):
        return "Unable to send input to process."



def start_process(process_id):

    registry = load_registry()

    if registry is None:
        return "Registry unavailable."

    registry_data = registry.get("processes", {}).get(process_id)

    if registry_data is None:
        return "Process not found."

    if not registry_data.get("enabled", False):
        return "Process is disabled."

    if get_process_status(process_id) == "RUNNING":
        return "Process is already running."

    entry_point = (
        PROCESSES_DIR / registry_data["entry_point"]
    ).resolve()

    if not entry_point.is_relative_to(PROCESSES_DIR.resolve()):
        return "Invalid process path."

    if not entry_point.is_file():
        return "Entry point does not exist."

    process_name = registry_data.get("name", process_id)
    log_path = LOG_DIR / f"{process_id}.log"

    try:
        log_file = open(log_path, "a", encoding="utf-8")
    except OSError as error:
        return f"Unable to open process log: {error}"

    master_fd = None
    slave_fd = None

    try:

        master_fd, slave_fd = pty.openpty()

        fcntl.ioctl(
            slave_fd,
            termios.TIOCSWINSZ,
            struct.pack("HHHH", 30, 100, 0, 0)
        )

        dependency_status = environment_manager.install_requirements(
            process_id
        )

        python_path = environment_manager.get_python_path(process_id)

        print(
            f"[Process Manager] Dependencies for {process_id}: "
            f"{dependency_status}"
        )

        process = subprocess.Popen(
            [str(python_path), "-u", str(entry_point)],
            cwd=entry_point.parent,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            shell=False,
            close_fds=True
        )

    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.TimeoutExpired
        ) as error:

        if master_fd is not None:
            os.close(master_fd)

        if slave_fd is not None:
            os.close(slave_fd)

        log_file.close()
        return f"Failed to start process: {error}"

    finally:

        if slave_fd is not None:
            try:
                os.close(slave_fd)
            except OSError:
                pass

    process_data = {
        "process": process,
        "master_fd": master_fd,
        "log_file": log_file,
        "log_path": log_path,
        "input_lock": threading.Lock(),
        "output_condition": threading.Condition(),
        "output_buffer": deque(maxlen=OUTPUT_BUFFER_SIZE),
        "output_sequence": 0
    }

    with process_lock:
        running_processes[process_id] = process_data

    reader_thread = threading.Thread(
        target=read_process_output,
        args=(process_id, process_data),
        daemon=True
    )

    process_data["reader_thread"] = reader_thread
    reader_thread.start()

    return f"Started {process_name} (PID: {process.pid})"




def stop_process(process_id):

    with process_lock:
        process_data = running_processes.get(process_id)

    if process_data is None:
        return "Process is not being tracked."

    process = process_data["process"]

    if process.poll() is None:

        try:
            process.terminate()
            process.wait(timeout=5)

        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    reader_thread = process_data.get("reader_thread")

    if reader_thread is not None:
        reader_thread.join(timeout=3)

    with process_lock:
        running_processes.pop(process_id, None)

    return f"Process {process_id} stopped."




def get_process_logs(process_id, max_lines=25):

    log_path = LOG_DIR / f"{process_id}.log"

    if not log_path.exists():
        return "No logs available."

    try:
        with open(log_path, "r", encoding="utf-8") as file:
            lines = file.readlines()

        return "".join(lines[-max_lines:])

    except OSError as error:
        return f"Unable to read logs: {error}"




initialize_registry()
