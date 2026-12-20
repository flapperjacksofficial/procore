# ProCore

ProCore is a Python-based server management application designed to help you manage processes, access server files, and monitor activity through a web-based dashboard.

---

# Usage

Before installing ProCore, you will need Python installed on your computer.

ProCore currently requires **Python 3.9 or newer** because of features used in the source code. It is recommended that you install the latest Python 3 release supported by the project.

## Installing Python

### Windows

1. Visit https://www.python.org/downloads/
2. Select the Windows download.
3. Open the downloaded installer.
4. Follow the installation instructions.
5. If using the traditional Windows installer, enable the option to add Python to PATH when available.
6. Finish the installation.

To check that Python installed correctly:

1. Open Command Prompt.
2. Type:

   `py --version`

3. Press Enter.

You should see your installed Python version.

Alternatively, you can install Python through Windows Package Manager using PowerShell:

`winget install Python.Python.3.14`

### macOS

1. Visit https://www.python.org/downloads/
2. Select the macOS download.
3. Download the installer package.
4. Open the downloaded `.pkg` file.
5. Follow the installation instructions.

Alternatively, if you have Homebrew installed, open Terminal and enter:

`brew install python`

To check your installation, open Terminal and enter:

`python3 --version`

### Linux

Most Linux distributions either include Python or provide it through their package manager.

Open your terminal and follow the instructions for your distribution.

**Ubuntu / Debian:**

`sudo apt update`

`sudo apt install python3 python3-pip python3-venv`

**Fedora:**

`sudo dnf install python3 python3-pip`

**Arch Linux:**

`sudo pacman -S python python-pip`

To verify your installation:

`python3 --version`

If your distribution is not listed, consult its documentation for installing Python 3.

---

# Installing ProCore

Acquire the latest installer from the ProCore REPO page.

The installer is named:

`procore-installer.py`

Place the installer in the directory where you want ProCore installed.

Open a terminal in that directory.

### Windows

1. Open the folder containing `procore-installer.py`.
2. Click the address bar in File Explorer.
3. Type `cmd` and press Enter.
4. Enter:

   `py procore-installer.py`

### macOS / Linux

1. Open Terminal.
2. Navigate to the directory containing the installer.
3. Enter:

   `python3 procore-installer.py`

The installer will connect to GitHub, locate the latest commit on the repository's default branch, and download the project.

ProCore will be installed into a folder named `procore` beside the installer.

The installer preserves existing user data when updating an installation.

It also creates an empty process registry if one does not already exist.

---

# Starting ProCore

After installation, open the newly created `procore` directory.

Before launching ProCore, install its required Python packages.

Open a terminal inside the ProCore directory and enter:

`python -m pip install -r requirements.txt`

On macOS and Linux, you may need to use:

`python3 -m pip install -r requirements.txt`

Once the dependencies have finished installing, launch the application using its main entry point:

Windows:

`py main.py`

macOS / Linux:

`python3 main.py`

**Important:** The current process manager uses Unix-specific modules. Native Windows operation is not yet supported by the current implementation. Windows compatibility is still being developed.

---

# Registering Processes

ProCore uses a JSON registry to determine which processes are available to the server manager.

The registry is located at:

`processes/process.json`

All registered process files and their folders should be placed inside the `processes` directory.

### Directory structure

A typical installation might look like this:

```text
ProCore/
│
├── main.py
├── requirements.txt
│
├── processes/
│   ├── process.json
│   │
│   ├── Minecraft/
│   │   ├── server.py
│   │   └── configuration/
│   │
│   └── Website/
│       └── app.py
│
├── logs/
│
└── src/
    ├── hostmanager.py
    ├── process_manager.py
    └── web/
```

You can create additional folders inside `processes` to organize your applications.

### Editing process.json

Open `processes/process.json` using a text editor.

A new installation should contain an empty registry:

```json
{
    "registry_version": 1,
    "processes": {}
}
```

To register a process, add an entry inside the `processes` object.

For example:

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

### Understanding the configuration

**Process ID**

`Minecraft-001`

This is the unique identifier used by ProCore to manage the process.

Each registered process should have its own unique ID.

**Name**

`Minecraft Server`

This is the name displayed by the process manager and dashboard.

**Entry Point**

`Minecraft/server.py`

This tells ProCore which Python file to execute.

The path is relative to the `processes` directory, not the main ProCore directory.

**Enabled**

`true`

Determines whether ProCore is allowed to start the process.

Set this to `false` to disable a registered process without removing its configuration.

### Adding another process

For example, if you want to register a website application, create:

`processes/Website/app.py`

Then add another entry:

```json
"Website-001": {
    "name": "Website Application",
    "entry_point": "Website/app.py",
    "enabled": true
}
```

Make sure the new entry is separated from the previous one with a comma.

Save the JSON file after making changes.

### Process logs

ProCore stores process logs in the root `logs` directory.

Each process receives its own log file named after its process ID.

For example:

`logs/Minecraft-001.log`

These logs can help identify errors and monitor application activity.

---

# Web Dashboard

ProCore includes a web-based dashboard for managing registered processes.

The dashboard is intended to provide access to process information and controls without requiring you to manage everything directly from the terminal.

Depending on the current server configuration, dashboard access is provided by the ProCore host manager.

Start ProCore and use the dashboard address reported by the application.

Available dashboard functionality includes:

- Viewing registered processes.
- Checking process status.
- Starting processes.
- Stopping processes.
- Opening a process console.
- Viewing live process output.
- Sending input to a running process.

---

# SFTP Access

ProCore includes an SFTP management component that uses the operating system's OpenSSH functionality.

SFTP provides a way to transfer and manage files remotely.

The intended ProCore file organization places registered application files inside the `processes` directory.

Use an SFTP client to connect using the server address, port, and authentication credentials configured for your server.

**Note:** SFTP availability depends on the host operating system's SSH/SFTP configuration and the current ProCore implementation.

---

# Updating ProCore

To update an existing installation:

1. Acquire the latest `procore-installer.py`.
2. Place it in the same directory as your existing ProCore installation.
3. Run the installer again.
4. Confirm that you want to continue.

The installer downloads the latest commit from GitHub and updates the application files.

Existing user data is preserved, including:

- Process registrations.
- Logs.
- Transfers.
- Certificates.
- Local settings.

The installer does not automatically install Python dependencies or launch ProCore after updating.

If a new release changes its dependencies, run the requirements installation command again.

---

# Helpful Tips

- Always make a backup of `processes/process.json` before making major changes.
- Make sure every process has a unique ID.
- Check that your entry point exists before registering a process.
- Keep your process folders organized.
- Check the logs directory when troubleshooting application errors.
- Avoid manually editing application files unless you understand the changes.
- Keep your Python installation updated.
- Never publish passwords, API tokens, or other private credentials in a public repository.
- Make sure your registered applications are trusted before allowing ProCore to launch them.

### Troubleshooting

**Python is not recognized**

Python may not have been added to your PATH. Check your installation and restart your terminal.

**Process not found**

Check that the process ID exists in `process.json`.

**Entry point does not exist**

Check that the file exists inside the `processes` directory and that its relative path is correct.

**Process is disabled**

Check the process configuration and make sure `"enabled"` is set to `true`.

**Registry unavailable**

Check that `processes/process.json` exists and contains valid JSON.

---

# Legal

ProCore is provided as software for server management and process administration.

You are responsible for the applications you register, the files you host, and the security of your server.

Do not use ProCore to host or distribute content that violates applicable laws or the rights of others.

Refer to the repository's license file for the applicable software licensing terms.