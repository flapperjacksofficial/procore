"""
Pancake Network - Cross-Platform SFTP Manager
---------------------------------------------
Uses the operating system's OpenSSH server for SFTP.

Supported:
- macOS
- Windows
- Linux

This module does not implement SFTP itself.
It checks and reports the system's SSH/SFTP availability.
"""

from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

TRANSFER_DIR = BASE_DIR / "transfers"

SFTP_PORT = 22
# ==========================================
# SYSTEM DETECTION
# ==========================================

def get_platform():
    """Identify the operating system."""

    system = platform.system().lower()

    if system == "windows":
        return "Windows"

    elif system == "darwin":
        return "macOS"

    elif system == "linux":
        return "Linux"

    return platform.system() or "Unknown"


# ==========================================
# NETWORK DETECTION
# ==========================================

def get_lan_ip():
    """Detect the local network IP address."""

    sock = socket.socket(
        socket.AF_INET,
        socket.SOCK_DGRAM
    )

    try:
        sock.connect(("192.0.2.1", 80))
        return sock.getsockname()[0]

    except OSError:
        return "Not detected"

    finally:
        sock.close()

# ==========================================        
# DIRECTORY INITIALIZATION
# ==========================================

def initialize():
    """Create the transfer directory if needed."""

    TRANSFER_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    return TRANSFER_DIR


# ==========================================
# SSH / SFTP STATUS
# ==========================================

def check_sftp_status(timeout=1.0):
    """Check whether SSH is listening on port 22."""

    ssh_client = shutil.which("ssh") is not None
    sftp_client = shutil.which("sftp") is not None

    listening = False
    error = None

    try:
        with socket.create_connection(
            ("127.0.0.1", SFTP_PORT),
            timeout=timeout
        ):
            listening = True

    except OSError as exc:
        error = str(exc)

    return {
        "platform": get_platform(),

        "status": (
            "SSH service is listening"
            if listening
            else "SSH service is not responding"
        ),

        "listening": listening,
        "ssh_client_available": ssh_client,
        "sftp_client_available": sftp_client,
        "port": SFTP_PORT,
        "error": error
    }
# ==========================================
# CONNECTION INFORMATION
# ==========================================

def get_connection_info():
    """Generate SFTP connection information."""

    host = get_lan_ip()

    return {
        "host": host,
        "port": SFTP_PORT,
        "protocol": "SFTP",
        "transfer_directory": str(initialize()),
        "address": f"sftp://{host}:{SFTP_PORT}"
    }


# ==========================================
# STATUS REPORT
# ==========================================

def get_status_report():
    """Generate a readable SFTP status report."""

    status = check_sftp_status()
    info = get_connection_info()

    lines = [
        "========== SFTP MANAGER ==========",
        f"Operating system: {status['platform']}",
        f"Service: {status['status']}",
        f"Port: {status['port']}",

        f"SSH client: "
        f"{'Available' if status['ssh_client_available'] else 'Not found'}",

        f"SFTP client: "
        f"{'Available' if status['sftp_client_available'] else 'Not found'}",

        f"LAN address: {info['host']}",
        f"Transfer folder: {info['transfer_directory']}",

        "",
        "Client connection settings:",
        f"Protocol: {info['protocol']}",
        f"Host: {info['host']}",
        f"Port: {info['port']}",

        "",
        "Account permissions determine which files",
        "an SFTP user can access.",
        "This module does not configure account restrictions.",

        "=================================="
    ]

    if status["error"]:
        lines.insert(
            4,
            f"Port check detail: {status['error']}"
        )

    return "\n".join(lines)
# ==========================================
# SSH SETTINGS
# ==========================================

def open_ssh_settings():
    """
    Open the operating system's SSH-related settings.

    This does not automatically enable or configure SSH.
    """

    system = platform.system().lower()

    try:

        if system == "darwin":

            subprocess.Popen([
                "open",
                "x-apple.systempreferences:com.apple.Sharing-Settings"
            ])

            return True

        elif system == "windows":

            subprocess.Popen([
                "cmd",
                "/c",
                "start",
                "",
                "ms-settings:optionalfeatures"
            ])

            return True

        elif system == "linux":

            # Linux desktop environments vary.
            # No universal settings command exists.

            return False

    except (OSError, subprocess.SubprocessError):
        return False

    return False
# ==========================================
# STANDALONE EXECUTION
# ==========================================

def main():
    """Run SFTP Manager independently."""

    initialize()

    print(get_status_report())


if __name__ == "__main__":
    main()
    