document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("tr").forEach((row) => {
        if (row.querySelector(".vacancy-row-action-required")) {
            row.classList.add("vacancy-row-action-required");
        } else if (row.querySelector(".vacancy-row-invited")) {
            row.classList.add("vacancy-row-invited");
        } else if (row.querySelector(".vacancy-row-rejected")) {
            row.classList.add("vacancy-row-rejected");
        }
    });
});
