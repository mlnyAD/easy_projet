from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit


def public_url_error(url: str) -> str | None:
    """
    Contrôle une adresse saisie par un administrateur client.

    Le serveur peut être amené à appeler cette adresse (test de
    connexion, API) : on refuse tout ce qui n'est pas http(s) vers un
    hôte public, pour empêcher d'atteindre le réseau interne du
    serveur (loopback, réseaux privés, link-local, métadonnées cloud).
    Retourne un message d'erreur, ou None si l'adresse est acceptable.
    """

    parts = urlsplit(url.strip())

    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "L'adresse doit commencer par http:// ou https://."

    try:
        infos = socket.getaddrinfo(
            parts.hostname,
            parts.port or (443 if parts.scheme == "https" else 80),
            proto=socket.IPPROTO_TCP,
        )
    except socket.gaierror:
        return f"L'hôte « {parts.hostname} » est introuvable."

    for info in infos:
        address = ipaddress.ip_address(info[4][0])

        if not address.is_global:
            return (
                "Cette adresse pointe vers un réseau interne : "
                "seule une adresse publique est acceptée pour une "
                "intégration personnalisée."
            )

    return None
