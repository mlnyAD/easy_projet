from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("companies", "0005_company_logo")]

    operations = [
        migrations.AddField(
            model_name="company",
            name="weekly_working_hours",
            field=models.DecimalField(
                max_digits=5,
                decimal_places=2,
                default=Decimal("35.00"),
                validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("168.00"))],
                verbose_name="Durée hebdomadaire de référence (h)",
                help_text="Base par personne utilisée pour les estimations de charge, sans tenir compte des absences ni des temps partiels.",
            ),
        ),
    ]
