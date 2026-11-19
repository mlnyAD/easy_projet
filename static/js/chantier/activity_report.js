

document.addEventListener(
    "DOMContentLoaded",
    function () {
        const form = document.querySelector(
            "[data-activity-report-form]"
        );

        if (!form) {
            return;
        }

        const statusElement = document.querySelector(
            "[data-activity-report-save-status]"
        );

        const hourInputs = form.querySelectorAll(
            "[data-hour-input]"
        );

        const commentInput = form.querySelector(
            "[name='global_comment']"
        );

        const weekTotalElement = document.querySelector(
            "[data-week-total]"
        );

        let saveTimer = null;
        let hasChanges = false;
        let isSaving = false;
        let isSubmitting = false;

        function parseHours(value) {
            const parsedValue = Number.parseFloat(
                String(value || "0").replace(",", ".")
            );

            return Number.isFinite(parsedValue)
                ? parsedValue
                : 0;
        }

        function setSaveStatus(
            message,
            isError = false
        ) {
            if (!statusElement) {
                return;
            }

            statusElement.textContent = message;

            statusElement.classList.toggle(
                "text-red-600",
                isError
            );

            statusElement.classList.toggle(
                "text-axcio-text-muted",
                !isError
            );

            statusElement.classList.toggle(
                "dark:text-axcio-text-muted-dark",
                !isError
            );
        }

        const initialDayTotal = Array.from(hourInputs)
            .reduce(
                function (total, input) {
                    return total + parseHours(input.value);
                },
                0
            );

        const initialWeekTotal = weekTotalElement
            ? parseHours(
                weekTotalElement.dataset.weekTotalInitial
            )
            : 0;

        function refreshWeekTotal() {
            if (!weekTotalElement) {
                return;
            }

            const currentDayTotal = Array.from(hourInputs)
                .reduce(
                    function (total, input) {
                        return total + parseHours(input.value);
                    },
                    0
                );

            const currentWeekTotal = (
                initialWeekTotal
                - initialDayTotal
                + currentDayTotal
            );

            weekTotalElement.textContent = (
                currentWeekTotal.toFixed(2)
                + " h"
            );
        }

        async function saveChanges() {
            if (
                !hasChanges
                || isSaving
                || isSubmitting
            ) {
                return true;
            }

            isSaving = true;
            setSaveStatus("Enregistrement…");

            const formData = new FormData(form);

            formData.set(
                "action",
                "save"
            );

            try {
                const response = await fetch(
                    form.getAttribute("action")
                    || window.location.href,
                    {
                        method: "POST",
                        body: formData,
                        credentials: "same-origin",
                    }
                );

                /*
                 * La vue Django redirige après un enregistrement valide.
                 * Une réponse non redirigée correspond à un formulaire
                 * invalide rendu à nouveau par le serveur.
                 */
                if (
                    !response.ok
                    || !response.redirected
                ) {
                    throw new Error(
                        "La saisie n'a pas pu être enregistrée."
                    );
                }

                hasChanges = false;

                setSaveStatus(
                    "Enregistré automatiquement."
                );

                return true;
            } catch (error) {
                setSaveStatus(
                    "Saisie non enregistrée. Vérifiez votre connexion.",
                    true
                );

                return false;
            } finally {
                isSaving = false;
            }
        }

        function scheduleSave() {
            hasChanges = true;

            setSaveStatus(
                "Modifications en cours…"
            );

            window.clearTimeout(saveTimer);

            saveTimer = window.setTimeout(
                saveChanges,
                1000
            );
        }

        hourInputs.forEach(
            function (input) {
                input.addEventListener(
                    "input",
                    function () {
                        refreshWeekTotal();
                        scheduleSave();
                    }
                );
            }
        );

        if (commentInput) {
            commentInput.addEventListener(
                "input",
                scheduleSave
            );
        }

        document.querySelectorAll(
            "[data-activity-save-before-leave]"
        ).forEach(
            function (link) {
                link.addEventListener(
                    "click",
                    async function (event) {
                        if (!hasChanges) {
                            return;
                        }

                        event.preventDefault();

                        window.clearTimeout(saveTimer);

                        const saved = await saveChanges();

                        if (saved) {
                            window.location.assign(
                                link.href
                            );
                        }
                    }
                );
            }
        );

        form.addEventListener(
            "submit",
            function (event) {
                const submitter = event.submitter;

                if (
                    submitter
                    && submitter.value === "submit"
                ) {
                    isSubmitting = true;
                    window.clearTimeout(saveTimer);
                }
            }
        );
    }
);