"use strict";

document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("form[data-recipients-url]").forEach((form) => {
        const bureau = form.hasAttribute("data-communication-form");
        const project = bureau ? form.querySelector("[data-scope-project]") : form.elements.project;
        const environment = bureau ? form.querySelector("[data-scope-environment-select]") : form.elements.environment;
        const container = form.querySelector("[data-scope-environment]");
        const list = form.querySelector(bureau ? "[data-scope-list]" : "[data-recipient-list]");
        const status = form.querySelector(bureau ? "[data-scope-status]" : "[data-recipient-status]");
        const all = form.querySelector("[data-scope-all]");
        const retry = form.querySelector("[data-retry-recipients]");
        const submit = form.querySelector('button[type="submit"]');
        if (!project || !environment || !list || !status || !all || !submit) return;
        const name = bureau ? "internal_recipients" : "recipients";
        let sequence = 0;
        let request;
        const inputs = () => [...list.querySelectorAll(`input[name="${name}"]`)];
        const updateAll = () => {
            const choices = inputs();
            const selected = choices.filter((input) => input.checked).length;
            all.checked = choices.length > 0 && selected === choices.length;
            all.indeterminate = selected > 0 && selected < choices.length;
            all.disabled = choices.length === 0;
        };
        const updatePurpose = (input) => {
            const select = input.closest("[data-communication-recipient-row]")?.querySelector("select");
            if (select) select.disabled = !input.checked;
        };
        async function refresh(preserve) {
            const selected = preserve ? new Set(inputs().filter((input) => input.checked).map((input) => input.value)) : new Set();
            if (request) request.abort();
            request = new AbortController();
            const current = ++sequence;
            container.hidden = Boolean(project.value);
            if (!project.value && !environment.value && environment.options.length === 2) environment.selectedIndex = 1;
            list.replaceChildren();
            updateAll();
            submit.disabled = true;
            if (retry) retry.hidden = true;
            status.textContent = "Chargement des destinataires…";
            const url = new URL(form.dataset.recipientsUrl, window.location.origin);
            if (project.value) url.searchParams.set("project", project.value);
            else if (environment.value) url.searchParams.set("environment", environment.value);
            try {
                const response = await fetch(url, {credentials: "same-origin", signal: request.signal, headers: {Accept: "application/json"}});
                const data = await response.json();
                if (current !== sequence) return;
                if (!response.ok || !Array.isArray(data.recipients)) throw new Error(data.error || "Liste indisponible.");
                data.recipients.forEach((recipient) => {
                    const row = document.createElement("div");
                    const label = document.createElement("label");
                    const input = document.createElement("input");
                    const text = document.createElement("span");
                    input.type = "checkbox"; input.name = name; input.value = recipient.id;
                    input.checked = selected.has(recipient.id);
                    text.textContent = recipient.label;
                    label.append(input, text);
                    if (bureau) {
                        row.className = "ep-communication-recipient-row";
                        row.dataset.communicationRecipientRow = "";
                        label.className = "ep-communication-recipient-identity";
                        input.dataset.communicationRecipientCheckbox = "";
                        const purpose = document.createElement("select");
                        purpose.name = `recipient_purpose_${recipient.id}`;
                        purpose.className = "ep-communication-recipient-purpose-select";
                        purpose.setAttribute("aria-label", `Rôle du destinataire ${recipient.label}`);
                        purpose.add(new Option("À", "ACTION")); purpose.add(new Option("CC", "INFORMATION"));
                        row.append(label, purpose); updatePurpose(input);
                    } else {
                        label.className = "flex min-h-11 items-center gap-3 rounded-md px-2 py-1 hover:bg-axcio-surface-alt dark:hover:bg-axcio-surface-alt-dark";
                        row.append(label);
                    }
                    list.append(row);
                });
                status.textContent = data.recipients.length ? "" : "Aucun destinataire disponible.";
                updateAll(); submit.disabled = false;
            } catch (error) {
                if (error.name === "AbortError" || current !== sequence) return;
                status.textContent = error.message || "Impossible de charger les destinataires.";
                if (retry) retry.hidden = false;
                // L'envoi externe reste possible ; le serveur contrôle les destinataires internes.
                submit.disabled = false;
            }
        }
        list.addEventListener("change", (event) => {
            if (event.target.name === name) { updatePurpose(event.target); updateAll(); }
        });
        all.addEventListener("change", () => { inputs().forEach((input) => { input.checked = all.checked; updatePurpose(input); }); updateAll(); });
        project.addEventListener("change", () => refresh(false));
        environment.addEventListener("change", () => refresh(false));
        if (retry) retry.addEventListener("click", () => refresh(false));
        form.addEventListener("reset", () => setTimeout(() => refresh(false), 0));
        refresh(true);
    });
});
