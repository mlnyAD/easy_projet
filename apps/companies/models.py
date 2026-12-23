

import uuid
from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from common.constants.company import (
    COMPANY_ADDRESS_LENGTH,
    COMPANY_CITY_LENGTH,
    COMPANY_COUNTRY_LENGTH,
    COMPANY_EMAIL_LENGTH,
    COMPANY_NAME_LENGTH,
    COMPANY_PHONE_LENGTH,
    COMPANY_POSTAL_CODE_LENGTH,
    COMPANY_SIRET_LENGTH,
    COMPANY_VAT_NUMBER_LENGTH,
)
from common.constants.project import (
    PROJECT_COORDINATE_DECIMAL_PLACES,
    PROJECT_COORDINATE_MAX_DIGITS,
)
from common.models import TimeStampedModel


siret_validator = RegexValidator(
    regex=rf"^\d{{{COMPANY_SIRET_LENGTH}}}$",
    message=(
        f"Le SIRET doit contenir exactement "
        f"{COMPANY_SIRET_LENGTH} chiffres."
    ),
)


class Company(TimeStampedModel):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="Identifiant",
    )

    name = models.CharField(
        max_length=COMPANY_NAME_LENGTH,
        verbose_name="Nom usuel",
    )

    weekly_working_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("35.00"),
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("168.00"))],
        verbose_name="Durée hebdomadaire de référence (h)",
        help_text="Base par personne utilisée pour les estimations de charge, sans tenir compte des absences ni des temps partiels.",
    )

    logo = models.ImageField(
        upload_to="companies/logos/",
        blank=True,
        null=True,
        verbose_name="Logo",
    )

    siret = models.CharField(
        "SIRET",
        max_length=COMPANY_SIRET_LENGTH,
        blank=True,
        validators=[siret_validator],
    )

    vat_number = models.CharField(
        "Numéro de TVA intracommunautaire",
        max_length=COMPANY_VAT_NUMBER_LENGTH,
        blank=True,
    )

    email = models.EmailField(
        max_length=COMPANY_EMAIL_LENGTH,
        blank=True,
        verbose_name="Adresse électronique",
    )

    phone = models.CharField(
        max_length=COMPANY_PHONE_LENGTH,
        blank=True,
        verbose_name="Téléphone",
    )

    address_1 = models.CharField(
        max_length=COMPANY_ADDRESS_LENGTH,
        blank=True,
        verbose_name="Adresse",
    )

    address_2 = models.CharField(
        max_length=COMPANY_ADDRESS_LENGTH,
        blank=True,
        verbose_name="Complément d'adresse",
    )

    address_3 = models.CharField(
        max_length=COMPANY_ADDRESS_LENGTH,
        blank=True,
        verbose_name="Complément d'adresse 2",
    )

    postal_code = models.CharField(
        max_length=COMPANY_POSTAL_CODE_LENGTH,
        blank=True,
        verbose_name="Code postal",
    )

    city = models.CharField(
        max_length=COMPANY_CITY_LENGTH,
        blank=True,
        verbose_name="Ville",
    )

    country = models.CharField(
        max_length=COMPANY_COUNTRY_LENGTH,
        blank=True,
        verbose_name="Pays",
    )

    latitude = models.DecimalField(
        max_digits=PROJECT_COORDINATE_MAX_DIGITS,
        decimal_places=PROJECT_COORDINATE_DECIMAL_PLACES,
        null=True,
        blank=True,
        editable=False,
        verbose_name="Latitude",
    )

    longitude = models.DecimalField(
        max_digits=PROJECT_COORDINATE_MAX_DIGITS,
        decimal_places=PROJECT_COORDINATE_DECIMAL_PLACES,
        null=True,
        blank=True,
        editable=False,
        verbose_name="Longitude",
    )

    ADDRESS_FIELDS = (
        "address_1",
        "address_2",
        "address_3",
        "postal_code",
        "city",
        "country",
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Active",
    )

    def save(self, *args, **kwargs):
        self.siret = "".join((self.siret or "").split())
        self.vat_number = (self.vat_number or "").strip().upper()

        # Une adresse modifiée rend les coordonnées du siège obsolètes :
        # elles seront recalculées à la prochaine consultation de la carte.
        if self.pk and not self._state.adding:
            previous = (
                Company.objects.filter(pk=self.pk)
                .values(*self.ADDRESS_FIELDS)
                .first()
            )

            if previous is not None and any(
                (previous[name] or "") != (getattr(self, name) or "")
                for name in self.ADDRESS_FIELDS
            ):
                self.latitude = None
                self.longitude = None

                update_fields = kwargs.get("update_fields")
                if update_fields is not None:
                    kwargs["update_fields"] = {
                        *update_fields,
                        "latitude",
                        "longitude",
                    }

        super().save(*args, **kwargs)
        
    @property
    def siret_display(self) -> str:
        """
        SIRET destiné à l'affichage.

        La valeur stockée reste normalisée, sans espaces.
        """
        digits = "".join(
            character
            for character in self.siret
            if character.isdigit()
        )

        groups = (
            digits[:3],
            digits[3:6],
            digits[6:9],
            digits[9:14],
        )

        return " ".join(
            group
            for group in groups
            if group
        )    

    class Meta:
        db_table = "company"
        ordering = ["name"]
        verbose_name = "Société"
        verbose_name_plural = "Sociétés"

    def __str__(self):
        return self.name
