

document.addEventListener("DOMContentLoaded", () => {
    const root = document.querySelector("[data-photo-editor]");
    if (!root) return;
    const status = root.querySelector("[data-status]");
    if (!window.Konva) {
        status.textContent = "L'éditeur n'a pas pu être chargé. Vérifiez la connexion Internet.";
        return;
    }
    const container = root.querySelector("[data-canvas]");
    const photo = new Image();
    let dirty = false;
    photo.onerror = () => { status.textContent = "La photo n'a pas pu être chargée."; };
    photo.onload = () => {
        const width = Math.min(container.clientWidth || 600, 1100, photo.naturalWidth);
        const scale = width / photo.naturalWidth;
        const height = Math.round(photo.naturalHeight * scale);
        if (height > 5000) { status.textContent = "Cette photo est trop haute pour l'éditeur."; return; }
        const stage = new Konva.Stage({container, width, height});
        const background = new Konva.Layer({listening: false});
        background.add(new Konva.Image({image: photo, width, height}));
        stage.add(background);
        const saved = JSON.parse(document.getElementById("photo-annotations").textContent);
        let coordinateWidth = saved.width || width;
        let revision = Number(root.dataset.revision);
        let layer = saved.layer ? Konva.Node.create(saved.layer) : new Konva.Layer();
        layer.scale({x: width / coordinateWidth, y: width / coordinateWidth});
        stage.add(layer);
        const controls = new Konva.Layer();
        const transformer = new Konva.Transformer({
            rotateEnabled: true,
            keepRatio: false,
            anchorSize: 14,
            borderStroke: "#248a8d",
            anchorStroke: "#248a8d",
            padding: 5,
        });
        controls.add(transformer);
        stage.add(controls);
        let tool = "draw", drawing = null, start = null;
        let history = [layer.toJSON()], cursor = 0;
        const deleteButton = root.querySelector("[data-delete]");
        const color = () => root.querySelector("[data-color]").value;
        function setSelection(nodes) {
            transformer.nodes(nodes);
            deleteButton.disabled = nodes.length === 0;
            controls.batchDraw();
        }
        function snapshot() {
            history = history.slice(0, cursor + 1);
            history.push(layer.toJSON());
            if (history.length > 50) history.shift();
            cursor = history.length - 1;
            dirty = true;
        }
        function configureObjects() {
            layer.getChildren().forEach(object => {
                object.draggable(tool === "select");
                object.off("dragend.opr transformend.opr");
                object.on("dragend.opr transformend.opr", snapshot);
            });
        }
        configureObjects();
        function restore() {
            setSelection([]);
            layer.destroy();
            layer = Konva.Node.create(history[cursor]);
            stage.add(layer);
            controls.moveToTop();
            configureObjects();
            layer.draw();
            dirty = true;
        }
        root.querySelectorAll("[data-tool]").forEach(button => button.addEventListener("click", () => {
            tool = button.dataset.tool;
            root.querySelectorAll("[data-tool]").forEach(item => item.setAttribute("aria-pressed", String(item === button)));
            setSelection([]);
            configureObjects();
            controls.batchDraw();
            status.textContent = tool === "select"
                ? "Touchez un objet pour le sélectionner. Déplacez-le ou utilisez ses poignées. Touchez la photo pour désélectionner."
                : "Outil : " + button.textContent + ". Tracez sur la photo.";
        }));
        stage.on("pointerdown", e => {
            if (tool === "select") {
                if (e.target === stage) {
                    setSelection([]);
                } else if (e.target.getLayer() === layer) {
                    setSelection([e.target]);
                }
                controls.batchDraw();
                return;
            }
            if (e.target.getLayer() === controls) return;
            if (e.evt.cancelable) e.evt.preventDefault();
            const p = layer.getRelativePointerPosition();
            if (!p) return;
            start = p;
            const common = {stroke: color(), strokeWidth: 3, lineCap: "round", lineJoin: "round"};
            if (tool === "text") {
                const text = window.prompt("Texte à ajouter :");
                if (text && text.trim()) { layer.add(new Konva.Text({x:p.x, y:p.y, text:text.trim().slice(0, 500), fontSize:20, fill:color()})); configureObjects(); snapshot(); }
                return;
            }
            if (tool === "draw") drawing = new Konva.Line({...common, points:[p.x,p.y]});
            if (tool === "arrow") drawing = new Konva.Arrow({...common, fill:color(), points:[p.x,p.y,p.x,p.y], pointerLength:12, pointerWidth:10});
            if (tool === "rect") drawing = new Konva.Rect({...common, x:p.x, y:p.y, width:0, height:0});
            if (tool === "circle") drawing = new Konva.Ellipse({...common, x:p.x, y:p.y, radiusX:0, radiusY:0});
            if (drawing) layer.add(drawing);
        });
        stage.on("pointermove", e => {
            if (!drawing) return;
            if (e.evt.cancelable) e.evt.preventDefault();
            const p = layer.getRelativePointerPosition();
            if (!p) return;
            if (tool === "draw") drawing.points(drawing.points().concat([p.x,p.y]));
            if (tool === "arrow") drawing.points([start.x,start.y,p.x,p.y]);
            if (tool === "rect") { drawing.x(Math.min(start.x,p.x)); drawing.y(Math.min(start.y,p.y)); drawing.width(Math.abs(start.x-p.x)); drawing.height(Math.abs(start.y-p.y)); }
            if (tool === "circle") { drawing.radiusX(Math.abs(start.x-p.x)); drawing.radiusY(Math.abs(start.y-p.y)); }
            layer.batchDraw();
        });
        stage.on("pointerup pointercancel", () => { if (drawing) { configureObjects(); snapshot(); drawing = null; } });
        root.querySelector("[data-undo]").addEventListener("click", () => { if (cursor > 0) { cursor--; restore(); } });
        root.querySelector("[data-redo]").addEventListener("click", () => { if (cursor < history.length - 1) { cursor++; restore(); } });
        deleteButton.addEventListener("click", () => {
            const selected = transformer.nodes()[0];
            if (!selected || selected.getLayer() !== layer) return;
            setSelection([]);
            selected.destroy();
            layer.batchDraw();
            snapshot();
            status.textContent = "Objet supprimé. Utilisez Annuler pour le restaurer.";
        });
        root.querySelector("[data-save]").addEventListener("click", async () => {
            const buttons = Array.from(root.querySelectorAll("button"));
            const previousDisabled = buttons.map(button => button.disabled);
            buttons.forEach(button => { button.disabled = true; });
            stage.listening(false);
            try {
                controls.hide();
                const canvas = stage.toCanvas({pixelRatio: Math.min(photo.naturalWidth / width, 2)});
                const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
                if (!blob) throw new Error("Le navigateur n'a pas pu produire l'image.");
                const form = new FormData();
                form.set("revision", String(revision));
                form.set("annotations", JSON.stringify({width: coordinateWidth, layer: JSON.parse(layer.toJSON())}));
                form.set("image", blob, "photo-annotee.png");
                const response = await fetch(root.dataset.saveUrl, {
                    method: "POST", body: form, credentials: "same-origin",
                    headers: {"X-CSRFToken": root.querySelector("[name=csrfmiddlewaretoken]").value},
                });
                const result = await response.json();
                if (!response.ok) throw new Error(result.error || "L'enregistrement a échoué.");
                revision = result.revision;
                dirty = false;
                status.textContent = "Annotations et photo enregistrées dans la documentation.";
            } catch (error) {
                status.textContent = "Enregistrement impossible : " + error.message;
            } finally {
                controls.show();
                stage.listening(true);
                buttons.forEach((button, index) => { button.disabled = previousDisabled[index]; });
            }
        });
        root.querySelector("[data-download]").addEventListener("click", () => {
            try {
                controls.hide();
                const link = document.createElement("a");
                link.download = "photo-annotee.png";
                link.href = stage.toDataURL({pixelRatio: Math.min(photo.naturalWidth / width, 2)});
                link.click();
                status.textContent = "Image téléchargée. Utilisez Enregistrer pour conserver les annotations dans Easy Projet.";
            } catch (_) { status.textContent = "Impossible de produire l'image. Essayez une photo plus petite."; }
            finally { controls.show(); }
        });
        window.addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
        status.textContent = "Outil : Trait. Tracez sur la photo.";
    };
    photo.src = root.dataset.imageUrl;
});
