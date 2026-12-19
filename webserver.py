
from flask import (
    Flask,
    send_from_directory,
    jsonify,
    session,
    redirect,
    request
)
from pathlib import Path
import hostmanager
import process_manager
import secrets
import os
import threading
from functools import wraps


app = Flask(__name__)

app.secret_key = os.environ.get(
    "DASHBOARD_SECRET",
    secrets.token_hex(32)
)



def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("authenticated"):
            return jsonify({
                "error": "Authentication required"
            }), 401

        return function(*args, **kwargs)

    return wrapper


WEB_DIR = Path(__file__).parent / "web"



@app.route("/")
def homepage():

    if not session.get("authenticated"):
        return send_from_directory(WEB_DIR, "login.html")

    return send_from_directory(WEB_DIR, "index.html")


@app.route("/<path:filename>")
def website_files(filename):

    if filename.endswith(".html"):
        if filename != "login.html" and not session.get("authenticated"):
            return redirect("/")

    return send_from_directory(WEB_DIR, filename)




@app.route("/api/server-info")
@login_required
def api_server_info():

    return jsonify({
        "server": hostmanager.get_server_info()
    })




@app.route("/api/connections")
@login_required
def api_connections():

    with hostmanager.client_lock:
        clients = hostmanager.active_clients

    return jsonify({
        "active_clients": clients,
        "maximum_clients": hostmanager.MAX_CLIENTS
    })




@app.route("/api/processes")
@login_required
def api_processes():

    processes = process_manager.get_process_list()

    result = []

    for process in processes:

        result.append({
            "id": process["id"],
            "name": process["name"],
            "description": process.get("description", "None"),
            "status": process_manager.get_process_status(
                process["id"]
            )
        })

    return jsonify({
        "processes": result
    })




@app.route("/api/login", methods=["POST"])
def api_login():

    data = request.get_json()

    if not data:
        return jsonify({
            "error": "Missing login data"
        }), 400

    password = data.get("password", "")

    dashboard_password = os.environ.get("DASHBOARD_PASSWORD")

    if not dashboard_password:
        return jsonify({
            "error": "Dashboard password is not configured."
        }), 503

    if not secrets.compare_digest(password, dashboard_password):
        return jsonify({
            "error": "Incorrect password"
        }), 401

    session.clear()
    session["authenticated"] = True

    return jsonify({
        "message": "Login successful"
    })




@app.route("/api/processes/<process_id>/start", methods=["POST"])
@login_required
def api_start_process(process_id):

    known_processes = {
        process["id"]
        for process in process_manager.get_process_list()
    }

    if process_id not in known_processes:
        return jsonify({"error": "Process not found"}), 404

    result = process_manager.start_process(process_id)

    status = process_manager.get_process_status(process_id)

    return jsonify({
        "message": result,
        "status": status
    })

@app.route("/api/processes/<process_id>/stop", methods=["POST"])
@login_required
def api_stop_process(process_id):

    known_processes = {
        process["id"]
        for process in process_manager.get_process_list()
    }

    if process_id not in known_processes:
        return jsonify({"error": "Process not found"}), 404

    result = process_manager.stop_process(process_id)

    status = process_manager.get_process_status(process_id)

    return jsonify({
        "message": result,
        "status": status
    })


if __name__ == "__main__":

    tcp_thread = threading.Thread(
        target=hostmanager.main,
        daemon=True
    )

    tcp_thread.start()

    print("Pancake Network TCP server starting...")
    print("Thou webserver is runnin on port 8080!")

    app.run(
        host="0.0.0.0",
        port=8080,
        debug=False
    )
