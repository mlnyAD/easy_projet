

"""Validation et enregistrement des annotations et de leur rendu GED."""
import json
import math
from django.core.exceptions import ValidationError
from django.db import transaction
from PIL import Image, UnidentifiedImageError

from apps.catalogs.models import CatalogValue
from apps.documents.services import DocumentService
from apps.documents.storage import get_document_storage
from .models import OprReservePhoto

MAX_JSON = 1024 * 1024
MAX_IMAGE = 20 * 1024 * 1024
ALLOWED_SHAPES = {"Line", "Arrow", "Rect", "Ellipse", "Text"}
ALLOWED_ATTRS = {
    "x", "y", "width", "height", "radiusX", "radiusY", "rotation",
    "scaleX", "scaleY", "offsetX", "offsetY", "strokeWidth", "fontSize",
    "pointerLength", "pointerWidth", "points", "stroke", "fill", "lineCap",
    "lineJoin", "text", "draggable", "visible", "opacity", "tension",
}
STRING_ATTRS = {"stroke", "fill", "lineCap", "lineJoin", "text"}
BOOLEAN_ATTRS = {"draggable", "visible"}


class AnnotationConflict(Exception):
    pass


def validate_annotations(raw):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_JSON:
        raise ValidationError("Les annotations sont trop volumineuses.")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError, RecursionError):
        raise ValidationError("Les annotations sont invalides.")
    if not isinstance(data, dict) or set(data) != {"width", "layer"}:
        raise ValidationError("Le format des annotations est invalide.")
    width = data["width"]
    if isinstance(width, bool) or not isinstance(width, (int, float)) or not math.isfinite(width) or not 1 <= width <= 5000:
        raise ValidationError("La largeur des annotations est invalide.")
    layer = data["layer"]
    if not isinstance(layer, dict) or layer.get("className") != "Layer" or not isinstance(layer.get("children"), list) or len(layer["children"]) > 500:
        raise ValidationError("La liste des annotations est invalide.")
    clean = []
    for node in layer["children"]:
        if not isinstance(node, dict) or node.get("className") not in ALLOWED_SHAPES or not isinstance(node.get("attrs"), dict):
            raise ValidationError("Une annotation est invalide.")
        attrs = {}
        for key, value in node["attrs"].items():
            if key not in ALLOWED_ATTRS:
                continue
            if key == "points":
                if not isinstance(value, list) or len(value) > 20000 or len(value) % 2:
                    raise ValidationError("Un tracé est invalide.")
                values = value
            else:
                values = [value]
            for item in values:
                if key in STRING_ATTRS:
                    if not isinstance(item, str) or len(item) > 500:
                        raise ValidationError("Une valeur d'annotation est invalide.")
                elif key in BOOLEAN_ATTRS:
                    if not isinstance(item, bool):
                        raise ValidationError("Une valeur d'annotation est invalide.")
                elif isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) or abs(item) > 1000000:
                    raise ValidationError("Une valeur d'annotation est invalide.")
            attrs[key] = value
        clean.append({"className": node["className"], "attrs": attrs})
    return {"width": width, "layer": {"className": "Layer", "attrs": {}, "children": clean}}


def validate_png(upload):
    if not upload or upload.size > MAX_IMAGE:
        raise ValidationError("Le rendu PNG est absent ou dépasse 20 Mo.")
    try:
        image = Image.open(upload)
        if image.format != "PNG" or image.width * image.height > 40000000:
            raise ValidationError("Le rendu doit être un PNG de 40 mégapixels maximum.")
        image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValidationError("Le rendu PNG est invalide.")
    upload.seek(0)


def save_annotations(*, photo_id, project, user, revision, annotations, image):
    data = validate_annotations(annotations)
    validate_png(image)
    storage = get_document_storage()
    created_key = None
    try:
        with transaction.atomic():
            photo = (
                OprReservePhoto.objects
                .select_for_update(of=("self",))
                .select_related("version__document", "annotated_document")
                .get(pk=photo_id, reserve__opr__project=project)
            )
            if photo.annotation_revision != revision:
                raise AnnotationConflict
            if photo.version.document.trashed_at is not None:
                raise ValidationError("La photo d'origine est dans la corbeille.")
            source = photo.version.document
            service = DocumentService(storage=storage)
            document = photo.annotated_document
            if document is None:
                lifecycle = CatalogValue.objects.get(catalog_type__code="DOCUMENT_LIFECYCLE", catalog_type__is_active=True, code="ACTIVE", is_active=True)
                title = (source.title[:120] + " — annotée")
                document = service.import_document(project=project, folder=source.folder, title=title, document_type=None, status=None, lifecycle=lifecycle, content=image, original_filename="photo-annotee.png", mime_type="image/png", user=user)
                document.refresh_from_db(fields=["current_version"])
                created_key = document.current_version.storage_key
                photo.annotated_document = document
            else:
                if document.pk == source.pk or document.project_id != project.pk or document.trashed_at is not None:
                    raise ValidationError("Le document annoté n'est plus disponible dans le projet.")
                version = service.version_service.create_version(document=document, content=image, original_filename="photo-annotee.png", mime_type="image/png", user=user)
                created_key = version.storage_key
            photo.annotations = data
            photo.annotation_revision += 1
            photo.save(update_fields=["annotations", "annotation_revision", "annotated_document", "updated_at"])
            return photo.annotation_revision
    except Exception:
        if created_key and storage.exists(created_key):
            storage.delete(created_key)
        raise
