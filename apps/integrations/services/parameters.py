from __future__ import annotations

from typing import Any

from django.conf import settings

from apps.integrations.models import ExternalIntegration
from apps.integrations.parameters import (
    ParameterSpec,
    get_parameter_specs,
)
from apps.integrations.secrets import decrypt_secrets


class IntegrationParameters:
    """
    Valeurs des paramètres d'une intégration, lues par les adaptateurs.

    - réglages non sensibles : ``ExternalIntegration.configuration`` ;
    - secrets : ``encrypted_secrets`` (chiffrés en base) ;
    - secours : réglage Django historique, uniquement pour une
      intégration globale ou en l'absence d'intégration (jamais pour
      une intégration propre à un client).
    """

    def __init__(
        self,
        integration: ExternalIntegration | None,
        provider_code: str,
    ) -> None:
        self.integration = integration
        self.provider_code = provider_code
        self.specs = {
            spec.name: spec
            for spec in get_parameter_specs(provider_code)
        }
        self._secrets: dict[str, str] | None = None

    # ------------------------------------------------------------------

    def _stored_secrets(self) -> dict[str, str]:
        if self._secrets is None:
            self._secrets = (
                decrypt_secrets(self.integration.encrypted_secrets)
                if self.integration is not None
                else {}
            )

        return self._secrets

    def _may_fall_back(self) -> bool:
        return self.integration is None or self.integration.is_global

    def get(self, name: str, default: str = "") -> str:
        spec: ParameterSpec = self.specs[name]
        value: Any = ""

        if self.integration is not None:
            if spec.is_secret:
                value = self._stored_secrets().get(name, "")
            else:
                value = self.integration.configuration.get(name, "")

        value = str(value or "").strip()

        if not value and spec.fallback_setting and self._may_fall_back():
            value = str(
                getattr(settings, spec.fallback_setting, "") or ""
            ).strip()

        return value or default

    def require(self, name: str) -> str:
        value = self.get(name)

        if not value:
            spec = self.specs[name]
            owner = (
                f" de l'intégration « {self.integration.name} »"
                if self.integration is not None
                else ""
            )
            raise RuntimeError(
                f"Le paramètre « {spec.label} »{owner} "
                "n'est pas renseigné."
            )

        return value

    def has_value(self, name: str) -> bool:
        return bool(self.get(name))
