

import json
from io import BytesIO

from PIL import Image
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from apps.opr.annotation_service import validate_annotations, validate_png


class AnnotationValidationTests(SimpleTestCase):
    def test_valid_annotations(self):
        value = {"width": 600, "layer": {"className": "Layer", "attrs": {}, "children": [{"className": "Rect", "attrs": {"x": 1, "width": 40, "stroke": "#ff0000"}}]}}
        self.assertEqual(validate_annotations(json.dumps(value))["layer"]["children"][0]["attrs"]["width"], 40)

    def test_rejects_image_node(self):
        value = {"width": 600, "layer": {"className": "Layer", "children": [{"className": "Image", "attrs": {}}]}}
        with self.assertRaises(ValidationError):
            validate_annotations(json.dumps(value))

    def test_rejects_invalid_width_and_nan(self):
        for width in (0, "600", float("nan")):
            value = {"width": width, "layer": {"className": "Layer", "children": []}}
            with self.assertRaises(ValidationError):
                validate_annotations(json.dumps(value))

    def test_accepts_png_and_rejects_invalid_file(self):
        output = BytesIO()
        Image.new("RGB", (5, 5), "white").save(output, format="PNG")
        upload = SimpleUploadedFile("photo.png", output.getvalue(), content_type="image/png")
        validate_png(upload)
        self.assertEqual(upload.tell(), 0)
        with self.assertRaises(ValidationError):
            validate_png(SimpleUploadedFile("photo.png", b"not an image", content_type="image/png"))
