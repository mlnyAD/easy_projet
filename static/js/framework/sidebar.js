

"use strict";

(function () {
    const STORAGE_KEY = "easy-projet-sidebar-collapsed";

    const sidebar = document.querySelector(
        "[data-sidebar]"
    );

    const toggleButton = document.querySelector(
        "[data-sidebar-toggle]"
    );

    if (!sidebar) {
        return;
    }

    // En dessous de 1024 px, la sidebar est un tiroir (voir layout.css).
    const drawerQuery = window.matchMedia(
        "(max-width: 1023px)"
    );

    const backdrop = document.createElement("div");
    backdrop.className = "ep-sidebar-backdrop";
    backdrop.hidden = true;
    sidebar.parentNode.insertBefore(backdrop, sidebar);

    function isDrawer() {
        return drawerQuery.matches;
    }

    function isCollapsed() {
        return (
            sidebar.dataset.sidebarCollapsed === "true"
        );
    }

    function isOpen() {
        return sidebar.dataset.sidebarOpen === "true";
    }

    function renderButton(expanded) {
        if (!toggleButton) {
            return;
        }

        const label = expanded
            ? "Réduire le menu"
            : "Déployer le menu";

        toggleButton.setAttribute(
            "aria-expanded",
            String(expanded)
        );
        toggleButton.setAttribute("aria-label", label);
        toggleButton.setAttribute("title", label);

        const icon = toggleButton.querySelector(
            "[data-sidebar-toggle-icon]"
        );

        if (icon) {
            icon.setAttribute(
                "data-lucide",
                expanded
                    ? "panel-left-close"
                    : "panel-left-open"
            );

            if (window.lucide) {
                window.lucide.createIcons();
            }
        }
    }

    function renderState(collapsed) {
        sidebar.dataset.sidebarCollapsed = String(
            collapsed
        );

        renderButton(!collapsed);
    }

    function setOpen(open) {
        sidebar.dataset.sidebarOpen = String(open);
        backdrop.hidden = !open;
        renderButton(open);
    }

    function saveState(collapsed) {
        localStorage.setItem(
            STORAGE_KEY,
            collapsed ? "true" : "false"
        );
    }

    function loadState() {
        return (
            localStorage.getItem(STORAGE_KEY)
            === "true"
        );
    }

    // Infobulle du menu réduit : un seul élément, positionné au survol.
    const tooltip = document.createElement("div");
    tooltip.className = "ep-nav-tooltip";
    tooltip.setAttribute("role", "tooltip");
    tooltip.hidden = true;
    document.body.appendChild(tooltip);

    function showTooltip(item) {
        if (isDrawer() || !isCollapsed()) {
            return;
        }

        const rect = item.getBoundingClientRect();

        tooltip.textContent = item.dataset.navLabel || "";
        tooltip.style.left = (rect.right + 8) + "px";
        tooltip.style.top = (rect.top + rect.height / 2) + "px";
        tooltip.hidden = false;
    }

    function hideTooltip() {
        tooltip.hidden = true;
    }

    [["mouseover", "mouseout"], ["focusin", "focusout"]].forEach(
        function (pair) {
            sidebar.addEventListener(pair[0], function (event) {
                const item = event.target.closest("[data-nav-label]");

                if (item) {
                    showTooltip(item);
                }
            });

            sidebar.addEventListener(pair[1], hideTooltip);
        }
    );

    function applyMode() {
        if (isDrawer()) {
            setOpen(false);
        } else {
            setOpen(false);
            renderState(loadState());
        }
    }

    if (toggleButton) {
        applyMode();

        drawerQuery.addEventListener("change", applyMode);

        toggleButton.addEventListener(
            "click",
            function () {
                if (isDrawer()) {
                    setOpen(!isOpen());
                    return;
                }

                const collapsed = !isCollapsed();

                renderState(collapsed);
                saveState(collapsed);
            }
        );

        backdrop.addEventListener(
            "click",
            function () {
                setOpen(false);
            }
        );

        sidebar.addEventListener(
            "click",
            function (event) {
                if (
                    isDrawer()
                    && event.target.closest("a[href]")
                ) {
                    setOpen(false);
                }
            }
        );

        document.addEventListener(
            "keydown",
            function (event) {
                if (
                    event.key === "Escape"
                    && isDrawer()
                    && isOpen()
                ) {
                    setOpen(false);
                    toggleButton.focus();
                }
            }
        );
    }

        // ------------------------------------------------------------
    // Menu utilisateur
    // ------------------------------------------------------------

    const userMenuContainer = document.querySelector(
        "[data-user-menu-container]"
    );

    const userMenuToggle = document.querySelector(
        "[data-user-menu-toggle]"
    );

    const userMenu = document.querySelector(
        "[data-user-menu]"
    );

    const userMenuChevron = document.querySelector(
        "[data-user-menu-chevron]"
    );

    function closeUserMenu() {
        if (!userMenu || !userMenuToggle) {
            return;
        }

        userMenu.classList.add("hidden");

        userMenuToggle.setAttribute(
            "aria-expanded",
            "false"
        );

        if (userMenuChevron) {
            userMenuChevron.classList.remove(
                "rotate-180"
            );
        }
    }

    function openUserMenu() {
        if (!userMenu || !userMenuToggle) {
            return;
        }

        userMenu.classList.remove("hidden");

        userMenuToggle.setAttribute(
            "aria-expanded",
            "true"
        );

        if (userMenuChevron) {
            userMenuChevron.classList.add(
                "rotate-180"
            );
        }
    }

    function isUserMenuOpen() {
        return (
            userMenu
            && !userMenu.classList.contains("hidden")
        );
    }

    if (
        userMenuContainer
        && userMenuToggle
        && userMenu
    ) {
        userMenuToggle.addEventListener(
            "click",
            function (event) {
                event.stopPropagation();

                if (isUserMenuOpen()) {
                    closeUserMenu();
                } else {
                    openUserMenu();
                }
            }
        );

        document.addEventListener(
            "click",
            function (event) {
                if (
                    !userMenuContainer.contains(
                        event.target
                    )
                ) {
                    closeUserMenu();
                }
            }
        );

        document.addEventListener(
            "keydown",
            function (event) {
                if (event.key === "Escape") {
                    closeUserMenu();
                    userMenuToggle.focus();
                }
            }
        );
    }
    
})();