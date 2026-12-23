"use strict";

/*
 * Replanification interactive des tâches sur le Gantt.
 *
 * - glisser une barre : décale la tâche ;
 * - glisser un bord (gauche ou droit) : change le début ou la fin ;
 * - à la dépose, le serveur calcule l'impact (aperçu) ; l'utilisateur
 *   confirme dans une fenêtre, puis la page est rechargée.
 *
 * Les dates sont des jours calendaires. Le script ne bascule que des
 * classes ep-* ; toutes les règles métier sont appliquées côté serveur.
 */
(function () {
    const EDGE_PX = 8;
    const CLICK_THRESHOLD_PX = 4;

    const container = document.querySelector("[data-gantt-container]");
    const dialog = document.getElementById("gantt-reschedule-dialog");
    const hint = document.querySelector("[data-reschedule-hint]");

    if (!container || !dialog || !hint) {
        return;
    }

    const periodStart = parseIso(container.dataset.periodStart);
    const periodDays = Number(container.dataset.periodDays);
    const urlTemplate = container.dataset.rescheduleUrl;
    const csrfToken = container.dataset.csrfToken;

    const content = dialog.querySelector("[data-reschedule-content]");
    const confirmButton = dialog.querySelector("[data-reschedule-confirm]");
    const cancelButton = dialog.querySelector("[data-reschedule-cancel]");

    let pending = null; // { bar, taskId, start, end, needsExtension }

    // ------------------------------------------------------------------
    // Dates
    // ------------------------------------------------------------------

    function parseIso(value) {
        return new Date(value + "T00:00:00Z");
    }

    function toIso(date) {
        return date.toISOString().slice(0, 10);
    }

    function addDays(date, days) {
        const result = new Date(date.getTime());
        result.setUTCDate(result.getUTCDate() + days);
        return result;
    }

    function formatDate(isoOrDate) {
        const date = typeof isoOrDate === "string"
            ? parseIso(isoOrDate)
            : isoOrDate;
        const day = String(date.getUTCDate()).padStart(2, "0");
        const month = String(date.getUTCMonth() + 1).padStart(2, "0");
        return day + "/" + month + "/" + date.getUTCFullYear();
    }

    // ------------------------------------------------------------------
    // Glisser-déposer
    // ------------------------------------------------------------------

    function dayWidth(bar) {
        return bar.parentElement.getBoundingClientRect().width / periodDays;
    }

    function modeAt(bar, event) {
        const rect = bar.getBoundingClientRect();
        const start = parseIso(bar.dataset.start);
        const end = parseIso(bar.dataset.end);
        const periodEnd = addDays(periodStart, periodDays - 1);

        // Un bord masqué par la période affichée n'est pas déplaçable.
        const canResizeStart = start >= periodStart;
        const canResizeEnd = end <= periodEnd;

        if (canResizeStart && event.clientX - rect.left <= EDGE_PX) {
            return "resize-start";
        }

        if (canResizeEnd && rect.right - event.clientX <= EDGE_PX) {
            return "resize-end";
        }

        return "move";
    }

    function computeDates(drag, deltaDays) {
        let start = drag.start;
        let end = drag.end;

        if (drag.mode === "move") {
            start = addDays(drag.start, deltaDays);
            end = addDays(drag.end, deltaDays);
        } else if (drag.mode === "resize-start") {
            start = addDays(drag.start, deltaDays);
            if (start > end) {
                start = end;
            }
        } else {
            end = addDays(drag.end, deltaDays);
            if (end < start) {
                end = start;
            }
        }

        return { start, end };
    }

    function applyPreview(drag, dates) {
        const startOffset = (dates.start - periodStart) / 86400000;
        const durationDays = (dates.end - dates.start) / 86400000 + 1;

        drag.bar.style.left = (startOffset / periodDays) * 100 + "%";
        drag.bar.style.width = (durationDays / periodDays) * 100 + "%";
    }

    function restoreBar(bar) {
        // Le serveur peut fournir une virgule décimale (locale française).
        bar.style.left = bar.dataset.left.replace(",", ".") + "%";
        bar.style.width = bar.dataset.width.replace(",", ".") + "%";
    }

    function showHint(event, dates) {
        hint.textContent =
            formatDate(dates.start) + " → " + formatDate(dates.end);
        hint.style.left = event.clientX + 14 + "px";
        hint.style.top = event.clientY + 14 + "px";
        hint.classList.remove("hidden");
    }

    function hideHint() {
        hint.classList.add("hidden");
    }

    function initBar(bar) {
        bar.classList.add("ep-planning-timeline-bar-editable");

        bar.addEventListener("pointermove", function (event) {
            if (bar.classList.contains("ep-planning-bar-dragging")) {
                return;
            }

            bar.classList.toggle(
                "ep-planning-bar-resize",
                modeAt(bar, event) !== "move"
            );
        });

        bar.addEventListener("pointerdown", function (event) {
            if (event.button !== 0 || pending) {
                return;
            }

            const drag = {
                bar: bar,
                mode: modeAt(bar, event),
                originX: event.clientX,
                start: parseIso(bar.dataset.start),
                end: parseIso(bar.dataset.end),
                dayWidth: dayWidth(bar),
                deltaDays: 0,
                moved: false,
            };

            bar.setPointerCapture(event.pointerId);
            bar.classList.add("ep-planning-bar-dragging");

            function onMove(moveEvent) {
                const dx = moveEvent.clientX - drag.originX;

                if (Math.abs(dx) >= CLICK_THRESHOLD_PX) {
                    drag.moved = true;
                }

                if (!drag.moved) {
                    return;
                }

                drag.deltaDays = Math.round(dx / drag.dayWidth);

                const dates = computeDates(drag, drag.deltaDays);

                applyPreview(drag, dates);
                showHint(moveEvent, dates);
            }

            function onEnd(endEvent) {
                bar.removeEventListener("pointermove", onMove);
                bar.removeEventListener("pointerup", onEnd);
                bar.removeEventListener("pointercancel", onCancel);
                bar.releasePointerCapture(endEvent.pointerId);
                bar.classList.remove("ep-planning-bar-dragging");
                hideHint();

                if (!drag.moved) {
                    return; // simple clic : le lien s'ouvre normalement
                }

                // Un déplacement ne doit pas ouvrir la fiche de la tâche.
                bar.addEventListener(
                    "click",
                    function (clickEvent) {
                        clickEvent.preventDefault();
                    },
                    { once: true, capture: true }
                );

                const dates = computeDates(drag, drag.deltaDays);

                if (
                    toIso(dates.start) === bar.dataset.start &&
                    toIso(dates.end) === bar.dataset.end
                ) {
                    restoreBar(bar);
                    return;
                }

                requestPreview(bar, dates);
            }

            function onCancel(cancelEvent) {
                bar.removeEventListener("pointermove", onMove);
                bar.removeEventListener("pointerup", onEnd);
                bar.removeEventListener("pointercancel", onCancel);
                bar.classList.remove("ep-planning-bar-dragging");
                hideHint();
                restoreBar(bar);
            }

            bar.addEventListener("pointermove", onMove);
            bar.addEventListener("pointerup", onEnd);
            bar.addEventListener("pointercancel", onCancel);
        });
    }

    // ------------------------------------------------------------------
    // Serveur
    // ------------------------------------------------------------------

    function endpoint(taskId) {
        return urlTemplate.replace(
            "00000000-0000-0000-0000-000000000000",
            taskId
        );
    }

    async function post(taskId, fields) {
        const body = new FormData();

        Object.keys(fields).forEach(function (name) {
            body.append(name, fields[name]);
        });

        const response = await fetch(endpoint(taskId), {
            method: "POST",
            body: body,
            headers: { "X-CSRFToken": csrfToken },
            credentials: "same-origin",
        });

        let data = {};
        try {
            data = await response.json();
        } catch (error) {
            data = { error: "Réponse inattendue du serveur." };
        }

        return { ok: response.ok, data: data };
    }

    async function requestPreview(bar, dates) {
        pending = {
            bar: bar,
            taskId: bar.dataset.taskId,
            start: toIso(dates.start),
            end: toIso(dates.end),
            needsExtension: false,
        };

        const result = await post(pending.taskId, {
            start_date: pending.start,
            end_date: pending.end,
        });

        if (!result.ok) {
            showError(result.data.error || "Replanification impossible.");
            return;
        }

        pending.needsExtension = result.data.requires_extension;
        showPlan(bar.dataset.taskName, result.data);
    }

    // ------------------------------------------------------------------
    // Fenêtre de confirmation
    // ------------------------------------------------------------------

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) {
            node.className = className;
        }
        if (text !== undefined) {
            node.textContent = text;
        }
        return node;
    }

    function changeLine(change) {
        const item = element("li");
        item.appendChild(element("span", "ep-font-medium", change.label));
        item.appendChild(document.createTextNode(" "));
        item.appendChild(
            element(
                "span",
                "ep-resched-dates",
                formatDate(change.old_start) + " → " +
                    formatDate(change.old_end) + "  ⇒  " +
                    formatDate(change.new_start) + " → " +
                    formatDate(change.new_end)
            )
        );
        return item;
    }

    function section(title, items, className) {
        const wrapper = element("div", "ep-resched-section");
        wrapper.appendChild(element("h3", "ep-resched-heading", title));
        const list = element("ul", "ep-resched-list " + (className || ""));
        items.forEach(function (item) {
            list.appendChild(item);
        });
        wrapper.appendChild(list);
        return wrapper;
    }

    function showPlan(taskName, plan) {
        content.replaceChildren();

        const moved = plan.task_changes.filter(function (c) {
            return c.reason === "Tâche déplacée";
        });
        const shifted = plan.task_changes.filter(function (c) {
            return c.reason !== "Tâche déplacée";
        });

        content.appendChild(
            section("Tâche", moved.map(changeLine))
        );

        if (shifted.length) {
            content.appendChild(
                section(
                    "Tâches successeurs décalées (" + shifted.length + ")",
                    shifted.map(changeLine)
                )
            );
        }

        if (plan.extensions.length) {
            content.appendChild(
                section(
                    "Extension nécessaire — en validant, vous étendez :",
                    plan.extensions.map(changeLine)
                )
            );
        }

        if (plan.warnings.length) {
            content.appendChild(
                section(
                    "Attention",
                    plan.warnings.map(function (text) {
                        return element("li", "", text);
                    })
                )
            );
        }

        confirmButton.style.display = "";
        cancelButton.textContent = "Annuler";
        openDialog();
    }

    function showError(message) {
        content.replaceChildren(element("p", "ep-m-danger-text", message));
        confirmButton.style.display = "none";
        cancelButton.textContent = "Fermer";
        openDialog();
    }

    function openDialog() {
        if (!dialog.open) {
            dialog.showModal();
        }
    }

    function abandon() {
        if (pending) {
            restoreBar(pending.bar);
        }
        pending = null;
    }

    cancelButton.addEventListener("click", function () {
        dialog.close();
    });

    // Fermeture par Échap ou par le bouton : la barre revient en place.
    dialog.addEventListener("close", abandon);

    confirmButton.addEventListener("click", async function () {
        if (!pending) {
            return;
        }

        confirmButton.disabled = true;

        const result = await post(pending.taskId, {
            start_date: pending.start,
            end_date: pending.end,
            commit: "1",
            extend: pending.needsExtension ? "1" : "0",
        });

        confirmButton.disabled = false;

        if (!result.ok) {
            showError(result.data.error || "Enregistrement impossible.");
            return;
        }

        // Enregistré : on recharge pour redessiner barres et dépendances.
        pending = null;
        dialog.close();
        window.location.reload();
    });

    document
        .querySelectorAll("[data-gantt-bar][data-reschedulable]")
        .forEach(initBar);
})();
