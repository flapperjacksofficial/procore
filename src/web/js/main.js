
document.addEventListener("DOMContentLoaded", () => {

    console.log("ProCore has been initialized!");

    const navigationLinks = document.querySelectorAll("nav a");

    navigationLinks.forEach(link => {

        link.addEventListener("click", () => {

            console.log(
                "Navigation selected:",
                link.textContent.trim()
            );

        });

    });

    // PROCESS MANAGER

    async function loadProcesses() {

        const processList = document.querySelector("#process-list");

        if (!processList) return;

        try {

            const response = await fetch("/api/processes", {
                cache: "no-store"
            });

            if (!response.ok) {
                throw new Error("Failed to retrieve processes.");
            }

            const data = await response.json();

            processList.innerHTML = "";

            const template = document.querySelector("#process-card-template");

            data.processes.forEach(process => {

                const card = template.content.cloneNode(true);

                const status = card.querySelector(".process-status");

                card.querySelector(".process-name").textContent = process.name;
                card.querySelector(".process-id").textContent = `ID: ${process.id}`;
                card.querySelector(".process-description").textContent = process.description;
                status.textContent = process.status;

                const startButton = card.querySelector('[data-action="start"]');
                const stopButton = card.querySelector('[data-action="stop"]');

                async function controlProcess(action) {

                    startButton.disabled = true;
                    stopButton.disabled = true;

                    status.textContent = "PROCESSING...";

                    try {

                        const response = await fetch(
                            `/api/processes/${encodeURIComponent(process.id)}/${action}`,
                            {
                                method: "POST"
                            }
                        );

                        const result = await response.json();

                        if (!response.ok) {
                            throw new Error(result.error || "Process operation failed.");
                        }

                        status.textContent = result.status;

                        console.log(result.message);

                    } catch (error) {

                        console.error("Process control failed:", error);

                        status.textContent = "ERROR";

                        alert(error.message);

                    } finally {

                        startButton.disabled = false;
                        stopButton.disabled = false;

                    }

                }

                startButton.addEventListener("click", () => {
                    controlProcess("start");
                });

                stopButton.addEventListener("click", () => {
                    controlProcess("stop");
                });

                processList.appendChild(card);

            });

        } catch (error) {

            console.error("Process loading failed:", error);
            processList.textContent = "Unable to load processes.";

        }

    }

    loadProcesses();

    // AUTOMATIC STATUS REFRESH

    if (document.querySelector("#process-list")) {

        setInterval(async () => {

            try {

                const response = await fetch("/api/processes", {
                    cache: "no-store"
                });

                if (!response.ok) return;

                const data = await response.json();

                document.querySelectorAll(".process-card").forEach(card => {

                    const processId = card.querySelector(".process-id")
                        .textContent.replace("ID: ", "");

                    const process = data.processes.find(
                        item => item.id === processId
                    );

                    if (process) {
                        card.querySelector(".process-status").textContent = process.status;
                    }

                });

            } catch (error) {

                console.error("Status refresh failed:", error);

            }

        }, 1000);

    }

    // CONSOLE ELEMENTS

    const consoleModal = document.querySelector("#console-modal");
    const consoleOutput = document.querySelector("#console-output");
    const consoleTitle = document.querySelector("#console-title");
    const consoleProcessId = document.querySelector("#console-process-id");
    const closeConsole = document.querySelector("#close-console");
    const consoleForm = document.querySelector("#console-form");
    const consoleInput = document.querySelector("#console-input");

    if (!consoleModal) return;

    let activeProcessId = null;
    let consoleLastSeen = 0;
    let consolePollTimer = null;
    let rawConsoleOutput = "";

    // CLOSE CONSOLE

    function closeProcessConsole() {

        consoleModal.style.display = "none";

        clearInterval(consolePollTimer);
        consolePollTimer = null;

        activeProcessId = null;

    }

    // TERMINAL OUTPUT CLEANUP

    function cleanTerminalOutput(output) {

        return output
            .replace(/\x1B\[[0-?]*[ -/]*[@-~]/g, "")
            .replace(/\x1B\][^\x07]*(\x07|\x1B\\)/g, "")
            .replace(/\x1B[@-_]/g, "");

    }

    // LIVE CONSOLE OUTPUT

    async function pollConsole() {

        if (!activeProcessId) return;

        try {

            const response = await fetch(
                `/api/processes/${encodeURIComponent(activeProcessId)}/console?last_seen=${consoleLastSeen}`,
                {
                    cache: "no-store"
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to retrieve console output.");
            }

            if (data.output) {

                rawConsoleOutput += data.output;

                consoleOutput.textContent = cleanTerminalOutput(rawConsoleOutput);

                consoleOutput.scrollTop = consoleOutput.scrollHeight;

            }

            consoleLastSeen = data.last_seen;

            if (data.status !== "RUNNING") {

                const stoppedProcessId = activeProcessId;

                closeProcessConsole();

                document.querySelectorAll(".process-card").forEach(card => {

                    const id = card.querySelector(".process-id")
                        .textContent.replace("ID: ", "");

                    if (id === stoppedProcessId) {
                        card.querySelector(".process-status").textContent = data.status;
                    }

                });

            }

        } catch (error) {

            console.error("Console polling failed:", error);

        }

    }

    // OPEN CONSOLE

    document.addEventListener("click", event => {

        const button = event.target.closest('[data-action="console"]');

        if (!button) return;

        const card = button.closest(".process-card");

        if (!card) return;

        activeProcessId = card.querySelector(".process-id")
            .textContent.replace("ID: ", "");

        consoleLastSeen = 0;
        rawConsoleOutput = "";

        consoleTitle.textContent = card.querySelector(".process-name").textContent;
        consoleProcessId.textContent = `Process ID: ${activeProcessId}`;

        consoleOutput.textContent = "";

        consoleModal.style.display = "flex";

        clearInterval(consolePollTimer);

        pollConsole();

        consolePollTimer = setInterval(pollConsole, 750);

        consoleInput.focus();

    });

    // CLOSE BUTTON

    closeConsole.addEventListener("click", closeProcessConsole);

    consoleModal.addEventListener("click", event => {

        if (event.target === consoleModal) {
            closeProcessConsole();
        }

    });

    // COMMAND INPUT

    consoleForm.addEventListener("submit", async event => {

        event.preventDefault();

        if (!activeProcessId) return;

        const command = consoleInput.value;

        if (!command.trim()) return;

        try {

            const response = await fetch(
                `/api/processes/${encodeURIComponent(activeProcessId)}/console`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ command })
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Unable to send command.");
            }

            consoleInput.value = "";

            consoleInput.focus();

        } catch (error) {

            alert(error.message);

        }

    });

});
