document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("[data-recipient-form]");
    if (!form) return;
    const project = form.elements.project;
    const list = form.querySelector("[data-recipient-list]");
    const status = form.querySelector("[data-recipient-status]");
    const retry = form.querySelector("[data-retry-recipients]");
    const submit = form.querySelector('button[type="submit"]');
    if (!project || !list || !status || !retry || !submit) return;
    let activeRequest = null;
    let sequence = 0;

    async function refresh(preserve) {
        const selected = preserve
            ? new Set(Array.from(list.querySelectorAll('input[name="recipients"]:checked'), input => input.value))
            : new Set();
        if (activeRequest) activeRequest.abort();
        activeRequest = new AbortController();
        const requestNumber = ++sequence;
        list.replaceChildren();
        submit.disabled = true;
        retry.hidden = true;
        status.textContent = "Chargement des destinataires…";
        const url = new URL(form.dataset.recipientsUrl, window.location.origin);
        if (project.value) url.searchParams.set("project", project.value);
        try {
            const response = await fetch(url, {credentials: "same-origin", signal: activeRequest.signal, headers: {"Accept": "application/json"}});
            if (!response.ok || response.redirected) throw new Error("Liste indisponible");
            const data = await response.json();
            if (requestNumber !== sequence) return;
            if (!Array.isArray(data.recipients)) throw new Error("Réponse invalide");
            data.recipients.forEach((recipient, index) => {
                const label = document.createElement("label");
                label.className = "flex min-h-11 items-center gap-3 rounded-md px-2 py-1 hover:bg-axcio-surface-alt dark:hover:bg-axcio-surface-alt-dark";
                const input = document.createElement("input");
                input.type = "checkbox";
                input.name = "recipients";
                input.value = recipient.id;
                input.id = `id_recipients_${index}`;
                input.checked = selected.has(recipient.id);
                const name = document.createElement("span");
                name.className = "text-sm font-medium";
                name.textContent = recipient.label;
                label.append(input, name);
                list.append(label);
            });
            status.textContent = data.recipients.length
                ? (project.value ? "Participants du projet sélectionné." : "Participants de vos projets.")
                : "Aucun autre participant disponible pour cette sélection.";
            submit.disabled = false;
        } catch (error) {
            if (error.name === "AbortError" || requestNumber !== sequence) return;
            status.textContent = "Impossible de charger les destinataires. Vérifiez votre connexion puis réessayez.";
            retry.hidden = false;
        }
    }

    project.addEventListener("change", () => refresh(false));
    retry.addEventListener("click", () => refresh(false));
    if (project.value) refresh(true);
});
