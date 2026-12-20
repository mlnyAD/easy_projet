

"""
Constantes de l'entité ExternalIntegration.
"""

from common.constants.common import (
    CODE_LENGTH,
    SHORT_TEXT_LENGTH,
)


# ============================================================================
# Code
# ============================================================================

INTEGRATION_CODE_LENGTH = CODE_LENGTH


# ============================================================================
# Libellés
# ============================================================================

INTEGRATION_NAME_LENGTH = SHORT_TEXT_LENGTH


# ============================================================================
# Référence sécurisée vers les credentials
# ============================================================================

INTEGRATION_CREDENTIAL_REFERENCE_LENGTH = 255


# ============================================================================
# Services réservés aux clients
# ============================================================================

# Types de service qui ne peuvent pas être fournis par une intégration
# globale AXCIO-DATA : leur coût doit être supporté par le client.
CLIENT_ONLY_SERVICE_TYPE_CODES = (
    "GENERATIVE_AI",
)
