"use strict";

/*
 * Menu contextuel du Gantt (clic droit, ou appui long sur écran tactile).
 *
 * Selon la ligne visée : ouvrir/modifier l'élément, ouvrir son lot,
 * ajouter une tâche dans le lot avec les dates de l'endroit cliqué.
 * Les droits sont appliqués côté serveur : une entrée « ajouter »
 * n'existe que si la ligne porte data-context-add-url.
 */
(function () {
    const LONG_PRESS_MS = 600;
    const MOVE_TOLERANCE_PX = 8;

    const container = document.querySelector("[data-gantt-container]");

    if (!container) {
        return;
    }

    const periodStart = parseIso(container.dataset.periodStart);
    const periodDays = Number(container.dataset.periodDays);

    const menu = document.createElement("div");
    menu.className = "ep-context-menu ep-context-menu-wide";
    menu.style.display = "none";
    menu.setAttribute("role", "menu");
    document.body.appendChild(menu);

    function parseIso(value) {
        const parts = value.split("-").map(Number);
        return new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    }

    function formatIso(date) {
        return date.toISOString().slice(0, 10);
    }

    function dayAt(clientX) {
        const rect = container.getBoundingClientRect();
        const ratio = Math.min(Math.max((clientX - rect.left) / rect.width, 0), 0.999999);
        const date = new Date(periodStart.getTime());
        date.setUTCDate(date.getUTCDate() + Math.floor(ratio * periodDays));
        return date;
    }

    function hide() {
        menu.style.display = "none";
        menu.replaceChildren();
    }

    function addEntry(label, icon, href) {
        const link = document.createElement("a");
        link.className = "ep-menu-item";
        link.href = href;
        link.setAttribute("role", "menuitem");

        const glyph = document.createElement("i");
        glyph.setAttribute("data-lucide", icon);
        glyph.className = "h-4 w-4";
        link.appendChild(glyph);
        link.appendChild(document.createTextNode(label));

        menu.appendChild(link);
    }

    function addUrl(base, day) {
        const iso = formatIso(day);
        const params = new URLSearchParams({
            initial_start_date: iso,
            initial_end_date: iso,
            start_date: iso,
            end_date: iso,
            next: window.location.pathname + window.location.search,
        });
        return base + "&" + params.toString();
    }

    function show(row, clientX, clientY) {
        const data = row.dataset;
        menu.replaceChildren();

        const kind = data.contextLabel;
        const openLabel = kind === "Projet" ? "Ouvrir le projet" : "Modifier : " + kind.toLowerCase();
        addEntry(openLabel, "pencil", data.contextOpenUrl);

        if (data.contextParentUrl) {
            addEntry("Ouvrir le lot de travaux", "folder-open", data.contextParentUrl);
        }

        if (data.contextAddUrl) {
            const label = kind === "Tâche"
                ? "Ajouter une tâche dans ce lot"
                : "Ajouter une tâche";
            addEntry(label, "plus", addUrl(data.contextAddUrl, dayAt(clientX)));
        }

        menu.style.display = "block";

        const width = menu.offsetWidth;
        const height = menu.offsetHeight;
        menu.style.left = Math.max(0, Math.min(clientX, window.innerWidth - width - 4)) + "px";
        menu.style.top = Math.max(0, Math.min(clientY, window.innerHeight - height - 4)) + "px";

        if (window.lucide && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    }

    container.addEventListener("contextmenu", function (event) {
        const row = event.target.closest("[data-planning-row][data-context-open-url]");

        if (!row) {
            return;
        }

        event.preventDefault();
        show(row, event.clientX, event.clientY);
    });

    /* Appui long (tactile). */
    let pressTimer = null;
    let pressOrigin = null;

    function cancelPress() {
        if (pressTimer !== null) {
            window.clearTimeout(pressTimer);
            pressTimer = null;
        }
    }

    container.addEventListener("pointerdown", function (event) {
        if (event.pointerType !== "touch") {
            return;
        }

        const row = event.target.closest("[data-planning-row][data-context-open-url]");

        if (!row) {
            return;
        }

        pressOrigin = { x: event.clientX, y: event.clientY };
        pressTimer = window.setTimeout(function () {
            pressTimer = null;
            show(row, pressOrigin.x, pressOrigin.y);
        }, LONG_PRESS_MS);
    });

    container.addEventListener("pointermove", function (event) {
        if (
            pressTimer !== null &&
            Math.hypot(event.clientX - pressOrigin.x, event.clientY - pressOrigin.y) > MOVE_TOLERANCE_PX
        ) {
            cancelPress();
        }
    });

    container.addEventListener("pointerup", cancelPress);
    container.addEventListener("pointercancel", cancelPress);

    document.addEventListener("pointerdown", function (event) {
        if (menu.style.display !== "none" && !menu.contains(event.target)) {
            hide();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            hide();
        }
    });

    window.addEventListener("scroll", hide, true);
    window.addEventListener("resize", hide);
})();
