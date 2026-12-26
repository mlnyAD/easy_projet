"use strict";

/* Personnalisation de l'accueil : ouverture, fermeture, ordre des éléments. */
(function () {
    const dialog = document.getElementById("dashboard-dialog");
    const openButton = document.querySelector("[data-dashboard-open]");

    if (!dialog || !openButton) {
        return;
    }

    const list = dialog.querySelector("[data-dashboard-library]");

    openButton.addEventListener("click", function () {
        dialog.showModal();

        if (window.lucide && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    });

    dialog.querySelector("[data-dashboard-close]").addEventListener("click", function () {
        dialog.close();
    });

    list.addEventListener("click", function (event) {
        const up = event.target.closest("[data-dashboard-up]");
        const down = event.target.closest("[data-dashboard-down]");
        const item = event.target.closest("[data-dashboard-item]");

        if (!item || (!up && !down)) {
            return;
        }

        if (up && item.previousElementSibling) {
            list.insertBefore(item, item.previousElementSibling);
        }

        if (down && item.nextElementSibling) {
            list.insertBefore(item.nextElementSibling, item);
        }
    });
})();
