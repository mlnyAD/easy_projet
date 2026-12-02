

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("opr", "0002_oprreservephoto"), ("documents", "0015_doeclassificationproposal_and_more")]
    operations = [
        migrations.AddField(model_name="oprreservephoto", name="annotations", field=models.JSONField(blank=True, default=dict)),
        migrations.AddField(model_name="oprreservephoto", name="annotation_revision", field=models.PositiveIntegerField(default=0)),
        migrations.AddField(model_name="oprreservephoto", name="annotated_document", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="opr_annotated_photos", to="documents.document")),
    ]
