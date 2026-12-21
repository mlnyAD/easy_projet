from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.documents.integrations.resolver import (
    DocumentIntegrationResolver,
)
from apps.integrations.forms import ExternalIntegrationForm
from apps.integrations.models import ExternalIntegration


from apps.users.models import User


class GlobalIntegrationTests(TestCase):
    """
    Intégrations globales AXCIO-DATA et intégrations personnalisées.
    """

    @classmethod
    def setUpTestData(cls):
        cls.environment = ClientEnvironment.objects.create(
            company=Company.objects.create(name="Client A"),
        )
        cls.other_environment = ClientEnvironment.objects.create(
            company=Company.objects.create(name="Client B"),
        )

        cls.system_admin = User.objects.create(
            company=cls.environment.company,
            email="global-integrations-admin@example.com",
            first_name="System",
            last_name="Admin",
            is_system_admin=True,
        )

        service_catalog = CatalogType.objects.create(
            code="INTEGRATION_SERVICE_TYPE", label="Service",
        )
        provider_catalog = CatalogType.objects.create(
            code="INTEGRATION_PROVIDER", label="Fournisseur",
        )
        status_catalog = CatalogType.objects.create(
            code="INTEGRATION_CONNECTION_STATUS", label="État",
        )

        def value(catalog, code, order=10):
            return CatalogValue.objects.create(
                catalog_type=catalog,
                code=code,
                label=code,
                sort_order=order,
            )

        cls.office = value(service_catalog, "OFFICE")
        cls.ai = value(service_catalog, "GENERATIVE_AI", 20)
        cls.onlyoffice = value(provider_catalog, "ONLYOFFICE")
        cls.office365 = value(provider_catalog, "MICROSOFT_365", 20)
        cls.connected = value(status_catalog, "CONNECTED")
        cls.failed = value(status_catalog, "FAILED", 20)

    def make(self, name, *, environment=None, provider=None,
             service=None, status=None, active=True, code=None):
        return ExternalIntegration.objects.create(
            client_environment=environment,
            service_type=service or self.office,
            provider=provider or self.onlyoffice,
            connection_status=status or self.connected,
            code=code or name.upper(),
            name=name,
            is_active=active,
        )

    def select(self, environment):
        return list(
            DocumentIntegrationResolver._select_integrations(
                client_environment=environment,
                service_type_code="OFFICE",
            )
        )

    # -- règle 1 : le global s'applique sans intégration propre ------

    def test_global_is_used_when_client_has_none(self):
        shared = self.make("Global")

        self.assertTrue(shared.is_global)
        self.assertEqual(self.select(self.environment), [shared])

    def test_client_integration_replaces_global(self):
        self.make("Global")
        own = self.make(
            "Propre",
            environment=self.environment,
            provider=self.office365,
        )

        self.assertEqual(self.select(self.environment), [own])

    def test_other_clients_keep_using_global(self):
        shared = self.make("Global")
        self.make("Propre", environment=self.environment)

        self.assertEqual(self.select(self.other_environment), [shared])

    def test_no_silent_fallback_when_own_is_not_connected(self):
        self.make("Global")
        self.make(
            "Propre",
            environment=self.environment,
            status=self.failed,
        )

        self.assertEqual(self.select(self.environment), [])

    def test_disabled_own_integration_returns_to_global(self):
        shared = self.make("Global")
        self.make(
            "Propre",
            environment=self.environment,
            active=False,
        )

        self.assertEqual(self.select(self.environment), [shared])

    # -- règle 3 : l'IA ne peut pas être globale -------------------

    def test_ai_cannot_be_global(self):
        integration = ExternalIntegration(
            service_type=self.ai,
            provider=self.onlyoffice,
            connection_status=self.connected,
            code="IA",
            name="IA",
        )

        with self.assertRaises(ValidationError):
            integration.clean()

    def test_ai_is_allowed_for_a_client(self):
        integration = ExternalIntegration(
            client_environment=self.environment,
            service_type=self.ai,
            provider=self.onlyoffice,
            connection_status=self.connected,
            code="IA",
            name="IA",
        )

        integration.clean()

    def test_global_form_rejects_ai(self):
        form = ExternalIntegrationForm(
            data={
                "scope": "global",
                "service_type": self.ai.pk,
                "provider": self.onlyoffice.pk,
                "connection_status": self.connected.pk,
                "code": "AI",
                "name": "IA",
                "priority": 100,
                "is_active": "on",
            },
            user=self.system_admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("service_type", form.errors)

    # -- unicité du code -------------------------------------------

    def test_global_code_is_unique(self):
        self.make("Un", code="DOC")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make("Deux", code="DOC")

    def test_same_code_allowed_global_and_client(self):
        self.make("Global", code="DOC")
        self.make("Propre", environment=self.environment, code="DOC")

    def test_form_rejects_duplicate_global_code(self):
        self.make("Un", code="DOC")

        form = ExternalIntegrationForm(
            data={
                "service_type": self.office.pk,
                "provider": self.onlyoffice.pk,
                "connection_status": self.connected.pk,
                "code": "doc",
                "name": "Autre",
                "priority": 100,
                "is_active": "on",
                "scope": "global",
            },
            user=self.system_admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("code", form.errors)
