

"use strict";

(function () {

    const components = document.querySelectorAll(
        "[data-file-upload]"
    );

    if (!components.length) {
        return;
    }


    function getFileInput(component) {
        return component.querySelector(
            'input[type="file"]'
        );
    }


    function getClearInput(component) {
        return component.querySelector(
            "[data-file-upload-clear]"
        );
    }


    function getNameElement(component) {
        return component.querySelector(
            "[data-file-upload-name]"
        );
    }


    function getPreviewImage(component) {
        return component.querySelector(
            "[data-file-upload-preview-image]"
        );
    }


    function getIcon(component) {
        return component.querySelector(
            "[data-file-upload-icon]"
        );
    }


    function supportsPreview(component) {
        return (
            component.dataset.fileUploadPreview
            === "true"
        );
    }


    function createPreviewImage(component) {
        const current = component.querySelector(
            "[data-file-upload-current]"
        );

        if (!current) {
            return null;
        }

        const icon = getIcon(component);

        if (icon) {
            icon.remove();
        }

        const image = document.createElement(
            "img"
        );

        image.alt = "";
        image.className =
            "ep-file-upload-preview";

        image.setAttribute(
            "data-file-upload-preview-image",
            ""
        );

        current.prepend(image);

        return image;
    }


    function clearPreview(component) {
        const image = getPreviewImage(
            component
        );

        if (image) {
            const objectUrl =
                image.dataset.objectUrl;

            if (objectUrl) {
                URL.revokeObjectURL(
                    objectUrl
                );
            }

            image.removeAttribute("src");
            image.classList.add(
                "hidden"
            );
        }

        const name = getNameElement(
            component
        );

        if (name) {
            name.textContent =
                "Suppression demandée";
        }
    }


    function updatePreview(
        component,
        file
    ) {
        const name = getNameElement(
            component
        );

        if (name) {
            name.textContent = file.name;
        }

        if (
            !supportsPreview(component)
            || !file.type.startsWith("image/")
        ) {
            return;
        }

        let image = getPreviewImage(
            component
        );

        if (!image) {
            image = createPreviewImage(
                component
            );
        }

        if (!image) {
            return;
        }

        const previousObjectUrl =
            image.dataset.objectUrl;

        if (previousObjectUrl) {
            URL.revokeObjectURL(
                previousObjectUrl
            );
        }

        const objectUrl =
            URL.createObjectURL(file);

        image.src = objectUrl;
        image.dataset.objectUrl =
            objectUrl;

        image.classList.remove(
            "hidden"
        );
    }

    function updateSelection(
        component,
        files
    ) {
        if (files.length === 1) {
            updatePreview(
                component,
                files[0]
            );

            return;
        }

        const name = getNameElement(
            component
        );

        if (name) {
            name.textContent = (
                `${files.length} fichiers sélectionnés : `
                + files
                    .map((file) => file.name)
                    .join(", ")
            );
        }
    }

    function bindComponent(component) {
        const fileInput = getFileInput(
            component
        );

        if (!fileInput) {
            return;
        }

        const clearInput = getClearInput(
            component
        );


        fileInput.addEventListener(
            "change",
            function () {

                const files =
                    Array.from(
                        fileInput.files || []
                    );

                if (!files.length) {
                    return;
                }

                if (clearInput) {
                    clearInput.checked =
                        false;

                    clearInput.dispatchEvent(
                        new Event("change")
                    );
                }

                updateSelection(
                    component,
                    files
                );
            }
        );


        const deleteButton = component.querySelector(
            "[data-file-upload-delete]"
        );

        const deleteLabel = component.querySelector(
            "[data-file-upload-delete-label]"
        );

        const nameElement = getNameElement(component);
        const originalName = nameElement
            ? nameElement.textContent
            : "";

        function renderDeleteState() {
            if (!deleteButton) {
                return;
            }

            deleteButton.setAttribute(
                "aria-pressed",
                String(clearInput.checked)
            );

            deleteButton.classList.toggle(
                "ep-file-upload-delete-active",
                clearInput.checked
            );

            if (deleteLabel) {
                deleteLabel.textContent = clearInput.checked
                    ? deleteButton.dataset.undoLabel
                    : deleteButton.dataset.deleteLabel;
            }
        }

        if (clearInput) {
            clearInput.addEventListener(
                "change",
                function () {
                    renderDeleteState();

                    if (!clearInput.checked) {
                        const image = getPreviewImage(component);

                        if (image && image.dataset.originalSrc) {
                            image.src = image.dataset.originalSrc;
                            image.classList.remove("hidden");
                        }

                        if (nameElement) {
                            nameElement.textContent = originalName;
                        }

                        return;
                    }

                    fileInput.value = "";

                    const image = getPreviewImage(component);

                    if (image && image.getAttribute("src")) {
                        image.dataset.originalSrc =
                            image.getAttribute("src");
                    }

                    clearPreview(
                        component
                    );
                }
            );

            if (deleteButton) {
                deleteButton.addEventListener(
                    "click",
                    function () {
                        clearInput.checked = !clearInput.checked;

                        clearInput.dispatchEvent(
                            new Event("change")
                        );
                    }
                );
            }
        }
    }


    components.forEach(
        bindComponent
    );

})();