"use strict";

document.addEventListener("DOMContentLoaded", () => {
    const target = document.querySelector("[data-unread-url]");
    if (!target) return;
    const style = target.dataset.unreadStyle;
    const panel = document.querySelector("[data-communication-panel]");
    const notice = panel && panel.querySelector("[data-unread-notice]");
    const chantierNotice = document.querySelector("[data-unread-chantier-notice]");
    let initialBadge = target.querySelector("[data-communication-unread-badge], [data-unread-badge]");
    const initialCount = initialBadge && initialBadge.textContent.includes("+")
        ? Number.POSITIVE_INFINITY
        : (initialBadge ? parseInt(initialBadge.textContent, 10) || 0 : 0);
    let initialized = false;
    let mostRecent = null;
    let busy = false;

    function updateBadge(count) {
        let badge = target.querySelector("[data-communication-unread-badge], [data-unread-badge]");
        if (!count) {
            if (badge) badge.remove();
            return;
        }
        if (!badge) {
            badge = document.createElement("span");
            if (style === "bureau") {
                badge.className = "ep-topbar-badge";
                badge.dataset.communicationUnreadBadge = "";
            } else {
                badge.className = "absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1 text-xs font-semibold text-white";
                badge.dataset.unreadBadge = "";
            }
            target.append(badge);
        }
        badge.textContent = count > 99 ? "99+" : String(count);
    }

    async function check() {
        if (busy || document.hidden) return;
        busy = true;
        try {
            const response = await fetch(target.dataset.unreadUrl, {credentials: "same-origin", cache: "no-store", headers: {Accept: "application/json"}});
            if (!response.ok || response.redirected) return;
            const data = await response.json();
            if (!Number.isInteger(data.count) || data.count < 0) return;
            const latest = typeof data.latest === "string" ? data.latest : null;
            const isNew = latest && ((initialized && (!mostRecent || latest > mostRecent)) || (!initialized && data.count > initialCount));
            if (isNew) {
                if (notice) notice.hidden = false;
                if (chantierNotice) chantierNotice.hidden = false;
            }
            if (latest && (!mostRecent || latest > mostRecent)) mostRecent = latest;
            initialized = true;
            updateBadge(data.count);
        } catch {
            // Conserve l'état actuel en cas d'indisponibilité réseau.
        } finally {
            busy = false;
        }
    }

    const refresh = notice && notice.querySelector("[data-unread-refresh]");
    if (refresh) refresh.addEventListener("click", async () => {
        const thread = panel.querySelector("[data-communication-thread]");
        if (!thread) return;
        if (thread.querySelector("details[open]") && !window.confirm("Actualiser refermera les messages ouverts. Continuer ?")) return;
        refresh.disabled = true;
        try {
            const response = await fetch(window.location.href, {credentials: "same-origin", cache: "no-store"});
            if (!response.ok || response.redirected) throw new Error();
            const page = new DOMParser().parseFromString(await response.text(), "text/html");
            const fresh = page.querySelector("[data-communication-panel] [data-communication-thread]");
            if (!fresh) throw new Error();
            thread.innerHTML = fresh.innerHTML;
            if (window.lucide) window.lucide.createIcons();
            notice.hidden = true;
        } catch {
            window.alert("Impossible d’actualiser la liste. Votre saisie en cours est conservée.");
        } finally {
            refresh.disabled = false;
        }
    });
    const chantierRefresh = chantierNotice && chantierNotice.querySelector("[data-unread-chantier-refresh]");
    if (chantierRefresh) chantierRefresh.addEventListener("click", () => window.location.reload());
    document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
    check();
    window.setInterval(check, 15000);
});
