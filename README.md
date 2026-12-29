# ProCore

> **Windows support is coming soon!** ProCore currently supports macOS and Linux. Native Windows support is in development.

ProCore is a server management platform designed to give you control over hosted processes, server connections, and file transfers through a centralized management system.

It combines a web dashboard, remote TCP management, isolated Python environments, SFTP integration, and automatic application updates.

**Current Version:** 1.2.0 (Beta)

---

## Features

- **Web Dashboard:** Manage your server and hosted processes through a browser.
- **Remote Server Access:** Connect to ProCore through its TCP server interface.
- **Process Management:** Start, stop, and monitor registered applications.
- **Live Process Console:** View process output and send commands remotely.
- **Python Environments:** Each registered process can have its own virtual environment and dependencies.
- **SFTP Integration:** Use your system's OpenSSH SFTP service for file transfers.
- **Automatic Updates:** Check for, download, validate, and install new ProCore releases.
- **Update Recovery:** Create backups and attempt rollback if an update fails.
- **Local Configuration:** Keep passwords and personal settings separate from application files.

---

## Installation

### Requirements

- macOS or Linux
- Python 3.9 or newer
- Internet connection for installation and updates

### 1. Download the installer

Download `procore-installer.py` from the repository:

https://github.com/flapperjacksofficial/procore/blob/main/procore-installer.py

### 2. Run the installer

Open a terminal in the directory containing the installer.

Run:

```bash
python3 procore-installer.py
```

The installer will:
1. Connect to the ProCore GitHub repository.
2. Find the latest commit.
3. Download the application.
4. Install ProCore into a folder named `procore` next to the installer.
5. Preserve existing user data when updating an existing installation.

### 3. Install dependencies

Enter the ProCore directory:

```bash
cd procore
```

Install the required Python packages:

```bash
python3 -m pip install -r requirements.txt
```

### 4. Start ProCore

```bash
python3 main.py
```

On the first launch, ProCore will ask you to configure:

- Web Dashboard password
- Command Line password

These credentials are stored locally and are used for their respective management interfaces.

---

## Connecting to ProCore

ProCore provides two primary management interfaces.

### Web Dashboard

The dashboard runs on port **8080**.

Once ProCore is running, open a browser and navigate to:

```text
http://SERVER_IP:8080
```

Replace `SERVER_IP` with the IP address of the machine running ProCore.

For example:

```text
http://192.168.0.100:8080
```

Log in using your Web Dashboard password.

The dashboard provides access to process management and server information.

### TCP Server Access

ProCore also provides a remote terminal-based management interface.

Default port:

```text
4000
```

To connect from another computer on the same network:

```bash
nc SERVER_IP 4000
```

Replace `SERVER_IP` with your ProCore server's IP address.

After connecting:

1. Enter your Command Line password.
2. Wait for authentication.
3. Select an option from the management menu.

Available functionality includes server information, connection status, process management, and settings.

---

## Process Management

ProCore uses a process registry to identify and manage hosted applications.

The registry is located at:

```text
processes/process.json
```

### Registering a Process

1. Open the `processes` directory.
2. Create a directory for your application.
3. Place the application's files inside it.
4. Add an entry to `process.json`.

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

The `entry_point` must be relative to the `processes` directory.

Example directory structure:

```text
ProCore/
├── processes/
│   ├── process.json
│   └── Minecraft/
│       ├── server.py
│       └── requirements.txt
├── logs/
├── transfers/
├── src/
├── main.py
└── updatedata.json
```

### Python Environments

ProCore uses its Environment Manager to manage Python environments for registered processes.

Each process can have its own environment:

```text
processes/
└── Minecraft/
    ├── server.py
    ├── requirements.txt
    └── .venv/
```

When an environment is created, ProCore can install dependencies from that process's `requirements.txt`.

ProCore also hashes the requirements file to determine whether dependencies need to be installed again.

This allows different hosted applications to maintain separate Python dependencies.

### Process Logs

Process output is stored in:

```text
logs/
```

Each process has its own log file.

Logs can be used to review output and troubleshoot application problems.

---

## SFTP File Transfers

ProCore includes an experimental SFTP integration through its SFTP Manager.

<badge>Work in Progress</badge>

**SFTP support is currently under development and may not function correctly on some operating systems, or may not function at all in certain environments.**

The integration is intended to work with the host operating system's OpenSSH SFTP service rather than running a separate SFTP server inside ProCore.

### Intended Connection Settings

| Setting | Value |
|---|---|
| Protocol | SFTP |
| Default port | 22 |
| Host | ProCore server's IP address |
| Username | Host operating system account |
| Authentication | Host-configured SSH credentials |

### Connecting

If your operating system has a working OpenSSH SFTP service and ProCore's integration is functioning correctly, you can attempt a connection using a graphical SFTP client or terminal:

```bash
sftp -P 22 username@SERVER_IP
```

Replace `username` with your host operating system username and `SERVER_IP` with your server's IP address.

### Important Limitations

- OpenSSH server must be installed and configured separately.
- Availability and compatibility may vary between operating systems.
- Authentication and filesystem permissions are controlled by the host OS.
- ProCore does not currently guarantee successful SFTP connections or transfers.
- The integration is subject to change as development continues.

SFTP should currently be considered an experimental feature rather than a production-ready component.
---

## Automatic Updates

ProCore includes an automatic update system.

When enabled, ProCore checks the published update metadata for a newer release.

The update process includes:

1. Checking the available version.
2. Validating update metadata.
3. Downloading the release package.
4. Verifying its SHA-256 checksum.
5. Validating the package contents.
6. Staging the update.
7. Creating a backup of existing application files.
8. Installing and verifying the new files.
9. Attempting rollback if installation fails.

ProCore also supports disabling automatic updates through its settings menu.

### User Data Preservation

Updates are designed to preserve local data, including:

- `local_data.json`
- `processes/`
- `logs/`
- `transfers/`
- `src/certificates/`

Keep backups of your configuration and hosted application files regardless of the update system.

---

## Project Structure

```text
ProCore/
├── main.py
├── procore-installer.py
├── gitpusher.py
├── updatedata.json
├── requirements.txt
├── local_data.json
│
├── processes/
│   └── process.json
│
├── logs/
├── transfers/
│
└── src/
    ├── environment_manager.py
    ├── hostmanager.py
    ├── local_settings.py
    ├── process_manager.py
    ├── SFTPManager.py
    ├── webserver.py
    └── web/
```

Some directories and configuration files are generated during installation or normal operation.

---

## Troubleshooting

**ProCore will not start**

- Check that Python is installed.
- Install dependencies from `requirements.txt`.
- Make sure you're running commands from the ProCore directory.
- Review terminal output for errors.

**Cannot access the Web Dashboard**

- Confirm ProCore is running.
- Check that you're using the correct server IP.
- Confirm port 8080 is reachable.
- Verify your Dashboard password.

**Cannot connect through TCP**

- Confirm ProCore is running.
- Check port 4000.
- Verify that you're using the Command Line password.

**SFTP connection fails**

- Confirm the host's OpenSSH server is running.
- Check that port 22 is reachable.
- Verify your operating system username and authentication credentials.
- Check account permissions.

**A hosted process will not start**

- Check that the process is registered.
- Verify its entry point.
- Check its `requirements.txt`.
- Review its log file.

---

## Development

ProCore is actively developed.

The project is designed to expand its server management capabilities over time, with additional functionality planned for future releases.

Contributions, testing, and feedback are welcome.

Repository:

https://github.com/flapperjacksofficial/procore

---

## License

ProCore is provided as a software project. Please review the repository's license for the applicable terms of use.