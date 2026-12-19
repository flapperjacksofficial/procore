
document.addEventListener("DOMContentLoaded", () => {

    console.log("The ServerAccess has been initialized!");

    const navigationLinks = document.querySelectorAll("nav a");

    navigationLinks.forEach(link => {

        link.addEventListener("click", () => {

            console.log(
                "Thou navigation has been selected cause ye:",
                link.textContent.trim()
            );

        });

    });

    async function loadProcesses() {

        const processList = document.querySelector("#process-list");

        // Only run this on the Processes page.
        if (!processList) return;

        try {

            const response = await fetch("/api/processes");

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
                card.querySelector(".process-status").textContent = process.status;

                const startButton = card.querySelector('[data-action="start"]');

                startButton.addEventListener("click", async () => {
                    const response = await fetch(`/api/processes/${process.id}/start`, {
                        method: "POST"
                    });

                    const result = await response.json();
                    status.textContent = result.status;
                });

                const stopButton = card.querySelector('[data-action="stop"]');
                stopButton.addEventListener("click", async () => {
                    const response = await fetch(`/api/processes/${process.id}/stop`, {
                        method: "POST"
                    });

                    const result = await response.json();
                    status.textContent = result.status;
                });

                processList.appendChild(card);

            });

        } catch (error) {

            console.error("Process loading failed:", error);
            processList.textContent = "Unable to load processes.";

        }

    }

    loadProcesses();

});
