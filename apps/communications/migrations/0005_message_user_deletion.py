from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("communications", "0004_alter_communicationmessageattachment_options"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CommunicationMessageUserDeletion",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("trashed_at", models.DateTimeField(verbose_name="Mis à la corbeille le")),
                ("permanently_deleted_at", models.DateTimeField(blank=True, null=True, verbose_name="Supprimé définitivement le")),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="user_deletions", to="communications.communicationmessage")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="communication_deletions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "db_table": "communication_message_user_deletion",
                "constraints": [models.UniqueConstraint(fields=("message", "user"), name="uniq_comm_message_user_deletion")],
                "indexes": [models.Index(fields=["user", "permanently_deleted_at", "trashed_at"], name="comm_trash_user_status_idx")],
            },
        ),
    ]
