from django.db import migrations


def add_status_column(apps, schema_editor):
    """
    La colonne « État » de la liste des licences est apparue après
    l'enregistrement de certaines préférences : elle restait masquée.
    """
    UserListPreference = apps.get_model("users", "UserListPreference")

    for preference in UserListPreference.objects.filter(
        list_identifier="licenses",
    ):
        columns = preference.visible_column_identifiers

        if isinstance(columns, list) and "status_label" not in columns:
            preference.visible_column_identifiers = [
                *columns,
                "status_label",
            ]
            preference.save(update_fields=["visible_column_identifiers"])


class Migration(migrations.Migration):
    dependencies = [
        ("users", "0010_user_preferred_application"),
    ]

    operations = [
        migrations.RunPython(add_status_column, migrations.RunPython.noop),
    ]
