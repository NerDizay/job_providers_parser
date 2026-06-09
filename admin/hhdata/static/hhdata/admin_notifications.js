(function () {
    const POLL_INTERVAL_MS = 30000;
    const CONTAINER_ID = "hh-admin-toast-container";
    const shownIds = new Set();

    function ensureContainer() {
        let container = document.getElementById(CONTAINER_ID);
        if (!container) {
            container = document.createElement("div");
            container.id = CONTAINER_ID;
            document.body.appendChild(container);
        }
        return container;
    }

    function showToast(notification) {
        if (shownIds.has(notification.id)) {
            return;
        }
        shownIds.add(notification.id);

        const container = ensureContainer();
        const toast = document.createElement("div");
        toast.className = `hh-admin-toast hh-admin-toast--${notification.level}`;
        toast.textContent = notification.message;
        container.appendChild(toast);
        window.setTimeout(() => toast.remove(), 30000);
    }

    async function poll() {
        try {
            const response = await fetch("/admin/hhdata/notifications/poll/", {
                credentials: "same-origin",
                headers: { "X-Requested-With": "XMLHttpRequest" },
            });
            if (!response.ok) {
                return;
            }
            const data = await response.json();
            data.notifications.forEach(showToast);
        } catch (_error) {
            // polling is best-effort
        }
    }

    function startPolling() {
        if (!document.body || !document.body.dataset.adminUtcOffset) {
            return;
        }
        poll();
        window.setInterval(poll, POLL_INTERVAL_MS);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", startPolling);
    } else {
        startPolling();
    }
})();
