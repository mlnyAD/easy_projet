from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass

from apps.catalogs.models import CatalogValue
from apps.integrations.models import ExternalIntegration

from .network import public_url_error
from .parameters import IntegrationParameters

TIMEOUT_SECONDS = 8


@dataclass(frozen=True, slots=True)
class ConnectionTestResult:
    """
    ok = None : aucun test n'existe pour ce fournisseur.
    """

    ok: bool | None
    message: str


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _get(url: str, *, public_only: bool) -> tuple[int, str]:
    """
    GET sans suivre les redirections. Retourne (statut, début du corps).
    """

    if public_only:
        error = public_url_error(url)

        if error:
            raise ValueError(error)

    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "EasyProjet-IntegrationTest"},
    )

    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read(200).decode(
                "utf-8", "replace"
            )
    except urllib.error.HTTPError as exc:
        # Une réponse HTTP prouve que le service répond.
        return exc.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise ValueError(f"Service injoignable : {reason}") from exc


def _test_onlyoffice(params: IntegrationParameters, *, public_only):
    server_url = params.require("server_url").rstrip("/")
    params.require("jwt_secret")

    status, body = _get(f"{server_url}/healthcheck", public_only=public_only)

    if status == 200 and body.strip().lower() == "true":
        return ConnectionTestResult(
            True, "ONLYOFFICE Docs répond (healthcheck)."
        )

    return ConnectionTestResult(
        False,
        f"Réponse inattendue du serveur ONLYOFFICE (HTTP {status}).",
    )


def _test_cadviewer(params: IntegrationParameters, *, public_only):
    params.require("cvkey")

    for name, label in (
        ("frontend_url", "frontend"),
        ("backend_url", "backend"),
    ):
        url = params.require(name)
        status, _ = _get(url, public_only=public_only)

        if status >= 500:
            return ConnectionTestResult(
                False,
                f"Le service CADViewer ({label}) répond en erreur "
                f"(HTTP {status}).",
            )

    return ConnectionTestResult(
        True, "Les deux services CADViewer répondent."
    )


_TESTS = {
    "ONLYOFFICE": _test_onlyoffice,
    "CADVIEWER": _test_cadviewer,
}


def test_connection(
    integration: ExternalIntegration,
) -> ConnectionTestResult:
    provider_code = integration.provider.code
    test = _TESTS.get(provider_code)

    if test is None:
        return ConnectionTestResult(
            None,
            "Aucun test de connexion n'est disponible pour ce "
            "fournisseur.",
        )

    try:
        params = IntegrationParameters(integration, provider_code)
        return test(params, public_only=not integration.is_global)
    except (RuntimeError, ValueError) as exc:
        return ConnectionTestResult(False, str(exc))


def apply_result(
    integration: ExternalIntegration,
    result: ConnectionTestResult,
) -> None:
    """
    Reporte le résultat dans l'état de connexion de l'intégration.
    """

    if result.ok is None:
        return

    status = CatalogValue.objects.filter(
        catalog_type__code="INTEGRATION_CONNECTION_STATUS",
        code="CONNECTED" if result.ok else "ERROR",
    ).first()

    if status is not None and status.pk != integration.connection_status_id:
        integration.connection_status = status
        integration.save(update_fields=["connection_status", "updated_at"])
