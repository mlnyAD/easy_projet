"use strict";

/* Volet « Support » de la barre supérieure : ouverture, fermeture. */
(function () {
    const panel = document.querySelector("[data-support-panel]");

    if (!panel) {
        return;
    }

    const openButtons = document.querySelectorAll("[data-support-open]");
    const closeButton = panel.querySelector("[data-support-close]");

    function isOpen() {
        return panel.classList.contains("ep-communication-panel-open");
    }

    function setOpen(open) {
        panel.classList.toggle("ep-communication-panel-open", open);
        panel.setAttribute("aria-hidden", open ? "false" : "true");

        openButtons.forEach(function (button) {
            button.setAttribute("aria-expanded", open ? "true" : "false");
        });

        if (open && window.lucide && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    }

    openButtons.forEach(function (button) {
        button.addEventListener("click", function () {
            setOpen(!isOpen());
        });
    });

    if (closeButton) {
        closeButton.addEventListener("click", function () {
            setOpen(false);
        });
    }

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape" && isOpen()) {
            setOpen(false);
        }
    });

    document.addEventListener("pointerdown", function (event) {
        if (
            isOpen() &&
            !panel.contains(event.target) &&
            !event.target.closest("[data-support-open]")
        ) {
            setOpen(false);
        }
    });
})();
