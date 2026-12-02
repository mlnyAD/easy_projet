

import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("opr", "0001_initial"), ("documents", "0015_doeclassificationproposal_and_more"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="OprReservePhoto",
            fields=[
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Créé le")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Modifié le")),
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("reserve", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="photos", to="opr.oprreserve")),
                ("version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="opr_reserve_photos", to="documents.documentversion")),
                ("added_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="added_opr_reserve_photos", to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table": "opr_reserve_photo", "ordering": ["created_at", "pk"], "constraints": [models.UniqueConstraint(fields=("reserve", "version"), name="uq_opr_reserve_photo_version")]},
        ),
    ]
