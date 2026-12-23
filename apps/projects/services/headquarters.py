"""
Siège de la société affiché sur la carte de localisation des projets.

Les coordonnées sont calculées à la première consultation puis conservées
sur la société ; elles sont recalculées quand l'adresse change.
"""

from __future__ import annotations

from dataclasses import dataclass

from .geocoding import ProjectGeocodingError, geocode_address


@dataclass(frozen=True)
class Headquarters:
    name: str
    address: str
    latitude: float | None = None
    longitude: float | None = None
    error: str | None = None

    @property
    def is_localized(self) -> bool:
        return self.latitude is not None and self.longitude is not None

    def as_map_data(self) -> dict:
        return {
            "name": self.name,
            "address": self.address,
            "latitude": self.latitude,
            "longitude": self.longitude,
        }


def build_company_address(company) -> str:
    parts = [
        company.address_1,
        company.address_2,
        company.address_3,
        company.postal_code,
        company.city,
        company.country,
    ]

    return ", ".join(part.strip() for part in parts if part and part.strip())


def get_headquarters(company) -> Headquarters | None:
    """
    Retourne le siège de la société, localisé si possible.

    None est retourné lorsqu'aucune société n'est connue.
    """

    if company is None:
        return None

    address = build_company_address(company)

    if not address:
        return Headquarters(
            name=company.name,
            address="",
            error="L'adresse du siège n'est pas renseignée.",
        )

    if company.latitude is None or company.longitude is None:
        try:
            coordinates = geocode_address(address)
        except ProjectGeocodingError as exc:
            return Headquarters(
                name=company.name, address=address, error=str(exc)
            )

        if coordinates is None:
            return Headquarters(
                name=company.name,
                address=address,
                error="Adresse du siège non localisable.",
            )

        company.latitude = coordinates.latitude
        company.longitude = coordinates.longitude
        company.save(update_fields=["latitude", "longitude", "updated_at"])

    return Headquarters(
        name=company.name,
        address=address,
        latitude=float(company.latitude),
        longitude=float(company.longitude),
    )
