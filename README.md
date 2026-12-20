# ProCore

ProCore is a server management project designed to help you manage processes and access your server through a web-based dashboard.

## Download ProCore

**[DOWNLOAD THE PROCORE INSTALLER](https://github.com/flapperjacksofficial/procore/blob/main/procore-installer.py)**

Download `procore-installer.py` and run it using Python. The installer will automatically download the latest version of ProCore from the repository.

For installation instructions, continue reading below.

---

## Usage

Acquire the installer from the [ProCore repository](https://github.com/flapperjacksofficial/procore) and run it using Python.

ProCore recommends Python 3.9 or newer.

### Installing Python

Skip to the Program Installation section if you already have Python installed.

**Windows:**

Open Command Prompt and paste:

`winget install Python.Python.3.14`

Alternatively, download Python directly from the official website:

https://www.python.org/downloads/

After installation, verify that Python is working by running:

`py --version`

**macOS:**

Download Python from the official website:

https://www.python.org/downloads/

Alternatively, if you have Homebrew installed, open Terminal and run:

`brew install python`

Verify the installation:

`python3 --version`

**Linux:**

For Ubuntu or Debian, open Terminal and run:

`sudo apt update`

`sudo apt install python3 python3-pip`

For Fedora:

`sudo dnf install python3 python3-pip`

For Arch Linux:

`sudo pacman -S python python-pip`

Verify the installation:

`python3 --version`

### Program Installation

1. Download `procore-installer.py` from the repository.
2. Open Command Prompt or Terminal in the folder containing the installer.
3. Run the installer.

**Windows:**

`py procore-installer.py`

**macOS and Linux:**

`python3 procore-installer.py`

The installer will download the latest version of ProCore and place it in a folder named `procore` next to the installer.

The installer is designed to preserve existing user data when updating an installation.

### Installing Dependencies

After installation, open a terminal inside the ProCore folder.

Run:

`python -m pip install -r requirements.txt`

On macOS or Linux, you may need to use:

`python3 -m pip install -r requirements.txt`

### Starting ProCore

Open a terminal inside the ProCore folder and run:

**Windows:**

`py main.py`

**macOS and Linux:**

`python3 main.py`

---

## Process Management

ProCore uses a process registry to keep track of registered processes.

The registry is located at:

`processes/process.json`

Each registered process needs an entry in the registry.

Example:

```json
{
    "registry_version": 1,
    "processes": {
        "Minecraft-001": {
            "name": "Minecraft Server",
            "entry_point": "Minecraft/server.py",
            "enabled": true
        }
    }
}
```

### Registering a Process

1. Open the `processes` folder.
2. Create a folder for your process.
3. Place the process files inside that folder.
4. Add the process to `process.json`.

The `entry_point` must point to the process's main Python file, relative to the `processes` folder.

For example:

```text
ProCore/
├── processes/
│   ├── process.json
│   └── Minecraft/
│       ├── server.py
│       └── server.properties
├── logs/
└── src/
```

In this example, the entry point would be:

`Minecraft/server.py`

### Process Logs

ProCore stores process logs inside the `logs` folder.

Logs help you review process output and troubleshoot problems.

---

## Web Dashboard

ProCore includes a web-based dashboard for managing your server.

The dashboard provides access to the available management features, including process management.

Dashboard functionality depends on the ProCore server components being started correctly.

---

## SFTP Access

ProCore includes an SFTP management component that checks for the availability of the operating system's OpenSSH server.

SFTP access depends on the SSH/SFTP service being installed and configured on the host machine.

You may need to enable or install OpenSSH through your operating system before using SFTP.

---

## Updating ProCore

To update ProCore, download and run the latest `procore-installer.py` from the repository.

The installer downloads the latest version of the project.

Existing user data is intended to be preserved, including:

- `processes`
- `logs`
- `transfers`
- `local_data.json`
- `src/certificates`
- `src/local_settings.py`

Do not manually delete these folders or files if you want to preserve your existing configuration and data.

---

## Helpful Tips

- Make sure Python is installed before running the installer.
- Run commands from the correct ProCore directory.
- Make sure your process entry points match the actual file locations.
- Keep backups of your process files and configuration.
- Check the logs folder when troubleshooting process problems.

**Windows compatibility:** Some process-management functionality currently relies on Unix-specific Python modules. Native Windows support for those components may not be available yet.

---

## Legal

ProCore is provided as a software project. You are responsible for how you configure and use it, including any processes, applications, or services you choose to run.

Please review the repository's license for the applicable terms of use.