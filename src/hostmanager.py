import socket
import threading
import time
from pathlib import Path

import local_settings
import process_manager
import SFTPManager


# HTML Imports
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# ==================================
# SERVER CONFIGURATION
# ==================================

HOST = "0.0.0.0"
PORT = 4000

MAX_CLIENTS = 10


# HTTPS 

HTTPS_HOST = "0.0.0.0"
HTTPS_PORT = 8443

BASE_DIR = Path(__file__).resolve().parent

SSL_CERT = BASE_DIR / "certificates" / "cert.pem"
SSL_KEY = BASE_DIR / "certificates" / "key.pem"


# ==================================
# CONNECTION MANAGEMENT
# ==================================

active_clients = 0
client_lock = threading.Lock()


# ==================================
# SERVER INFORMATION
# ==================================

def get_server_info():

    return (
        "PANCAKE NETWORK - SERVER INFORMATION\r\n"
        "------------------------------------\r\n"
        "Server: Flapperjacks1 Local Server\r\n"
        "Status: Operational\r\n"
    )


# ==================================
# TERMINAL MANAGEMENT
# ==================================

def clear_terminal(connection):
    connection.sendall(b"\033[2J\033[H")


def show_screen(connection, content):
    clear_terminal(connection)
    connection.sendall(content.encode("utf-8"))


def get_input(connection, prompt):

    connection.sendall(prompt.encode("utf-8"))

    data = connection.recv(1024)

    if not data:
        raise ConnectionResetError("Client disconnected")

    return data.decode("utf-8", errors="replace").strip()


# ==================================
# PROCESS INFORMATION
# ==================================

def get_process_information():

    processes = process_manager.get_process_list()

    if not processes:
        return "No registered processes found."

    output = ""

    for index, process in enumerate(processes, start=1):

        process_id = process["id"]

        status = process_manager.get_process_status(process_id)

        output += (
            f"[{index}] {process['name']}\r\n"
            f"    ID: {process_id}\r\n"
            f"    STATUS: {status}\r\n\r\n"
        )

    return output


# ==================================
# LIVE PROCESS CONSOLE
# ==================================

def process_log_viewer(connection, process_id, process_name):

    last_seen = 0
    input_buffer = ""

    old_timeout = connection.gettimeout()
    connection.settimeout(0.15)

    header = (
        "\r\n================================\r\n"
        f"        {process_name}\r\n"
        "================================\r\n"
        f"PROCESS ID: {process_id}\r\n"
        "LIVE PTY CONSOLE\r\n"
        "Type exit to return to the menu.\r\n"
        "Type stop to stop the process.\r\n"
        "--------------------------------\r\n"
    )

    try:

        connection.sendall(header.encode("utf-8"))

        while True:

            output, new_last_seen = process_manager.get_process_output(
                process_id,
                last_seen
            )

            if output:
                connection.sendall(output.encode("utf-8"))

            last_seen = new_last_seen

            if process_manager.get_process_status(process_id) == "STOPPED":

                connection.sendall(
                    b"\r\n[Process has stopped.]\r\n"
                )
                return

            try:

                data = connection.recv(1024)

                if not data:
                    raise ConnectionResetError(
                        "Client disconnected"
                    )

                input_buffer += data.decode(
                    "utf-8",
                    errors="replace"
                )

                while "\n" in input_buffer:

                    command, input_buffer = input_buffer.split("\n", 1)
                    command = command.rstrip("\r")

                    if command.strip().lower() == "exit":
                        return

                    if command.strip().lower() == "stop":

                        result = process_manager.stop_process(process_id)

                        connection.sendall(
                            f"\r\n{result}\r\n".encode("utf-8")
                        )
                        return

                    # Send the original line plus Enter to the PTY.
                    result = process_manager.send_process_input(
                        process_id,
                        command + "\n"
                    )

                    if result != "Input sent.":
                        connection.sendall(
                            f"\r\n{result}\r\n".encode("utf-8")
                        )

            except socket.timeout:
                continue

    finally:
        connection.settimeout(old_timeout)


# ==================================
# INDIVIDUAL PROCESS MENU
# ==================================

def process_details_menu(connection, process):

    process_id = process["id"]
    process_name = process["name"]

    while True:

        status = process_manager.get_process_status(process_id)

        screen = (
            "================================\r\n"
            f"        {process_name}\r\n"
            "================================\r\n"
            f"ID: {process_id}\r\n"
            f"DESCRIPTION: {process.get('description', 'None')}\r\n"
            f"STATUS: {status}\r\n"
            "--------------------------------\r\n"
            "[1] Start Process\r\n"
            "[2] Stop Process\r\n"
            "[3] Open Live Console\r\n"
            "[0] Back\r\n"
            "================================\r\n"
        )

        show_screen(connection, screen)

        choice = get_input(connection, "\r\nProcess> ")

        if choice == "1":

            result = process_manager.start_process(process_id)

        elif choice == "2":

            result = process_manager.stop_process(process_id)

        elif choice == "3":

            if status != "RUNNING":
                result = "Start the process before opening its console."
            else:
                process_log_viewer(
                    connection,
                    process_id,
                    process_name
                )
                continue

        elif choice == "0":
            return

        else:
            result = "Invalid selection."

        connection.sendall(
            f"\r\n{result}\r\n".encode("utf-8")
        )

        time.sleep(1)


# ==================================
# PROCESS MANAGER FRONTEND
# ==================================

def process_menu(connection):

    while True:

        processes = process_manager.get_process_list()

        screen = (
            "================================\r\n"
            "          PROCESS MANAGER\r\n"
            "================================\r\n"
        )

        if not processes:
            screen += "No registered processes.\r\n"

        else:

            for index, process in enumerate(processes, start=1):

                status = process_manager.get_process_status(
                    process["id"]
                )

                screen += (
                    f"[{index}] {process['name']}"
                    f" [{status}]\r\n"
                )

        screen += (
            "--------------------------------\r\n"
            "[0] Back\r\n"
            "================================\r\n"
        )

        show_screen(connection, screen)

        choice = get_input(connection, "\r\nSelect process: ")

        if choice == "0":
            return

        try:
            selected_index = int(choice) - 1

            if selected_index < 0:
                continue

            selected_process = processes[selected_index]

        except (ValueError, IndexError):

            connection.sendall(
                b"Invalid process selection.\r\n"
            )

            time.sleep(1)
            continue

        process_details_menu(connection, selected_process)

def settings_menu(connection):

    while True:

        updates = local_settings.updates_enabled()

        screen = (
            "================================\r\n"
            "          PROCORE SETTINGS\r\n"
            "================================\r\n"
            "[1] Change Dashboard Password\r\n"
            "[2] Change Command Line Password\r\n"
            f"[3] Automatic Updates: {'ON' if updates else 'OFF'}\r\n"
            "[0] Back\r\n"
            "================================\r\n"
        )

        show_screen(connection, screen)

        choice = get_input(connection, "\r\nSettings> ")

        if choice == "0":
            return

        elif choice in ("1", "2"):

            setting_name = (
                "dashboard_password"
                if choice == "1"
                else "command_line_password"
            )

            current_password = get_input(
                connection,
                "Current password: "
            )

            if not local_settings.verify_password(
                current_password,
                setting_name
            ):
                connection.sendall(
                    b"\r\nIncorrect password.\r\n"
                )
                time.sleep(2)
                continue

            new_password = get_input(
                connection,
                "New password: "
            )

            confirmation = get_input(
                connection,
                "Confirm new password: "
            )

            if not new_password:
                result = "Password cannot be empty."

            elif new_password != confirmation:
                result = "Passwords do not match."

            else:
                local_settings.change_password(
                    setting_name,
                    new_password
                )
                result = "Password successfully changed."

        elif choice == "3":

            local_settings.set_updates_enabled(not updates)

            result = (
                "Automatic updates enabled."
                if not updates
                else "Automatic updates disabled."
            )

        else:
            result = "Invalid selection."

        connection.sendall(
            f"\r\n{result}\r\n".encode("utf-8")
        )

        time.sleep(2)

# ==================================
# MAIN MENU
# ==================================

def get_main_menu():

    return (
        "\r\n"
        "================================\r\n"
        "         PROCORE NETWORK\r\n"
        "          SERVER ACCESS\r\n"
        "================================\r\n"
        " STATUS: CONNECTED\r\n"
        " AUTH: VERIFIED\r\n"
        "--------------------------------\r\n"
        " [1] Server Information\r\n"
        " [2] Connection Status\r\n"
        " [3] Process Manager\r\n"
        " [4] Settings\r\n"
        " [5] Help\r\n"
        " [0] Disconnect\r\n"
        "================================\r\n"
    )


# ==================================
# CLIENT HANDLER
# ==================================

def handle_client(connection, address):

    global active_clients

    print(f"Handling client: {address[0]}")

    try:

        password = get_input(
            connection,
            "Enter server password: "
        )

        clear_terminal(connection)

        if not local_settings.verify_password(
            password,
            "command_line_password"
        ):

            connection.sendall(
                b"Authentication failed!\r\n"
            )

            print(
                f"Authentication rejected: {address[0]}"
            )

            time.sleep(2)
            return

        connection.sendall(
            b"Authentication successful!\r\n"
        )

        print(
            f"Client authenticated: {address[0]}"
        )

        time.sleep(1)

        while True:

            show_screen(
                connection,
                get_main_menu()
            )

            choice = get_input(
                connection,
                "\r\nSelect an option: "
            )

            if choice == "1":

                response = get_server_info()

            elif choice == "2":

                response = (
                    "CONNECTION STATUS\r\n"
                    "-----------------\r\n"
                    "Status: Connected\r\n"
                    f"Client IP: {address[0]}\r\n"
                )

            elif choice == "3":

                process_menu(connection)
                continue

            elif choice == "4":

                settings_menu(connection)
                continue

            elif choice == "5":

                response = (
                    "PROCORE HELP\r\n"
                    "--------------------\r\n"
                    "Select a menu number and press Enter.\r\n"
                    "Use Process Manager to manage applications.\r\n"
                )

            elif choice == "0":

                connection.sendall(
                    b"Disconnecting. Goodbye!\r\n"
                )
                break

            else:
                response = "Unknown option.\r\n"

            show_screen(connection, response)

            time.sleep(2)
    except socket.timeout:

        print(
            f"Client timed out due to inactivity: {address[0]}"
        )

        try:
            connection.sendall(
                b"\r\nDisconnected: 10 minutes of inactivity.\r\n"
            )
        except OSError:
            pass
        
    except (ConnectionResetError, OSError) as error:

        print(
            f"Connection error ({address[0]}): {error}"
        )

    finally:

        connection.close()

        with client_lock:
            active_clients -= 1
            current_clients = active_clients

        print(
            f"Active clients: {current_clients}"
        )

def main():
    global active_clients
    server = socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM
    )

    server.setsockopt(
        socket.SOL_SOCKET,
        socket.SO_REUSEADDR,
        1
    )

    server.bind((HOST, PORT))
    server.listen(5)

    print("ProCore Network is active")
    print(f"Hosting on {HOST}:{PORT}")
    print(f"Maximum clients: {MAX_CLIENTS}")


    # ==================================
    # MAIN CONNECTION LISTENER
    # ==================================

    try:

        while True:

            connection, address = server.accept()

            print(
                f"Incoming connection: "
                f"{address[0]}:{address[1]}"
            )

            with client_lock:

                if active_clients >= MAX_CLIENTS:

                    connection.sendall(
                        b"Server is full. Try again later.\r\n"
                    )

                    connection.close()
                    continue

                active_clients += 1

                print(
                    f"Active clients: {active_clients}"
                )

            client_thread = threading.Thread(
                target=handle_client,
                args=(connection, address),
                daemon=True
            )

            client_thread.start()

    except KeyboardInterrupt:

        print("\nShutting down ProCore...")

    finally:

        server.close()

        print("Server socket closed.")

if __name__ == "__main__":
    main()