from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.integrations.forms import ExternalIntegrationForm
from apps.integrations.models import ExternalIntegration
from apps.integrations.parameters import form_field_name
from apps.integrations.secrets import decrypt_secrets, encrypt_secrets
from apps.integrations.services import connection_test
from apps.integrations.services.parameters import IntegrationParameters
from apps.users.models import User


class SecretsTests(TestCase):
    def test_round_trip_and_not_stored_in_clear(self):
        token = encrypt_secrets({"jwt_secret": "s3cr3t"})

        self.assertNotIn("s3cr3t", token)
        self.assertEqual(decrypt_secrets(token), {"jwt_secret": "s3cr3t"})

    def test_empty_values_are_not_stored(self):
        self.assertEqual(encrypt_secrets({"a": ""}), "")
        self.assertEqual(decrypt_secrets(""), {})

    def test_changed_key_is_reported(self):
        token = encrypt_secrets({"a": "b"})

        with override_settings(
            INTEGRATION_SECRETS_KEY="Zm9vYmFyYmF6cXV4Zm9vYmFyYmF6cXV4MTIzNDU2Nzg="
        ):
            with self.assertRaises(ValueError):
                decrypt_secrets(token)

    def test_key_is_mandatory_outside_development(self):
        with override_settings(
            INTEGRATION_SECRETS_KEY="",
            INTEGRATION_SECRETS_ALLOW_DERIVED_KEY=False,
        ):
            with self.assertRaises(ImproperlyConfigured):
                encrypt_secrets({"a": "b"})


class ProviderParametersTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Client A")
        cls.environment = ClientEnvironment.objects.create(
            company=cls.company,
        )
        cls.system_admin = User.objects.create(
            company=cls.company,
            email="params-admin@example.com",
            first_name="System",
            last_name="Admin",
            is_system_admin=True,
        )

        service = CatalogType.objects.create(
            code="INTEGRATION_SERVICE_TYPE", label="Service",
        )
        provider = CatalogType.objects.create(
            code="INTEGRATION_PROVIDER", label="Fournisseur",
        )
        status = CatalogType.objects.create(
            code="INTEGRATION_CONNECTION_STATUS", label="État",
        )

        def value(catalog, code, order=10):
            return CatalogValue.objects.create(
                catalog_type=catalog, code=code, label=code,
                sort_order=order,
            )

        cls.office = value(service, "OFFICE")
        cls.cad = value(service, "CAD_VIEWER", 20)
        cls.onlyoffice = value(provider, "ONLYOFFICE")
        cls.cadviewer = value(provider, "CADVIEWER", 20)
        cls.connected = value(status, "CONNECTED")
        cls.error = value(status, "ERROR", 20)

    def make(self, *, environment=None, **extra):
        return ExternalIntegration.objects.create(
            client_environment=environment,
            service_type=self.office,
            provider=self.onlyoffice,
            connection_status=self.connected,
            code="OO",
            name="OnlyOffice",
            **extra,
        )

    def form_data(self, **overrides):
        data = {
            "scope": "global",
            "service_type": self.office.pk,
            "provider": self.onlyoffice.pk,
            "connection_status": self.connected.pk,
            "code": "OO",
            "name": "OnlyOffice",
            "priority": 100,
            "is_active": "on",
            form_field_name("ONLYOFFICE", "server_url"): (
                "https://onlyoffice.example.com/"
            ),
            form_field_name("ONLYOFFICE", "jwt_secret"): "topsecret",
        }
        data.update(overrides)
        return data

    # -- lecture des paramètres --------------------------------------

    def test_reads_configuration_and_decrypted_secret(self):
        integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "abc"}),
        )

        params = IntegrationParameters(integration, "ONLYOFFICE")

        self.assertEqual(params.get("server_url"), "https://oo.example.com")
        self.assertEqual(params.get("jwt_secret"), "abc")

    @override_settings(ONLYOFFICE_URL="https://from-settings.example.com")
    def test_global_integration_falls_back_to_settings(self):
        integration = self.make()

        params = IntegrationParameters(integration, "ONLYOFFICE")

        self.assertEqual(
            params.get("server_url"), "https://from-settings.example.com"
        )

    @override_settings(ONLYOFFICE_URL="https://from-settings.example.com")
    def test_client_integration_never_uses_server_settings(self):
        integration = self.make(environment=self.environment)

        params = IntegrationParameters(integration, "ONLYOFFICE")

        self.assertEqual(params.get("server_url"), "")
        with self.assertRaises(RuntimeError):
            params.require("server_url")

    # -- formulaire --------------------------------------------------

    def test_form_stores_parameters_and_encrypts_secret(self):
        form = ExternalIntegrationForm(
            data=self.form_data(), user=self.system_admin
        )

        self.assertTrue(form.is_valid(), form.errors)
        integration = form.save()
        integration.refresh_from_db()

        self.assertEqual(
            integration.configuration["server_url"],
            "https://onlyoffice.example.com/",
        )
        self.assertNotIn("topsecret", integration.encrypted_secrets)
        self.assertNotIn("jwt_secret", integration.configuration)
        self.assertEqual(
            decrypt_secrets(integration.encrypted_secrets),
            {"jwt_secret": "topsecret"},
        )

    def test_required_parameters_are_enforced(self):
        form = ExternalIntegrationForm(
            data=self.form_data(**{
                form_field_name("ONLYOFFICE", "server_url"): "",
                form_field_name("ONLYOFFICE", "jwt_secret"): "",
            }),
            user=self.system_admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn(form_field_name("ONLYOFFICE", "server_url"), form.errors)
        self.assertIn(form_field_name("ONLYOFFICE", "jwt_secret"), form.errors)

    def test_blank_secret_keeps_the_stored_one(self):
        integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "keep-me"}),
        )

        form = ExternalIntegrationForm(
            data=self.form_data(**{
                form_field_name("ONLYOFFICE", "jwt_secret"): "",
            }),
            instance=integration,
            user=self.system_admin,
        )

        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        integration.refresh_from_db()

        self.assertEqual(
            decrypt_secrets(integration.encrypted_secrets),
            {"jwt_secret": "keep-me"},
        )

    def test_secret_is_never_rendered(self):
        integration = self.make(
            encrypted_secrets=encrypt_secrets({"jwt_secret": "keep-me"}),
        )

        form = ExternalIntegrationForm(
            instance=integration, user=self.system_admin
        )

        html = str(form[form_field_name("ONLYOFFICE", "jwt_secret")])

        self.assertNotIn("keep-me", html)

    def test_client_integration_refuses_internal_address(self):
        form = ExternalIntegrationForm(
            data=self.form_data(
                scope="client",
                client_environment=self.environment.pk,
                **{
                    form_field_name("ONLYOFFICE", "server_url"): (
                        "http://127.0.0.1:8080"
                    ),
                },
            ),
            user=self.system_admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            form_field_name("ONLYOFFICE", "server_url"), form.errors
        )

    def test_global_integration_accepts_internal_address(self):
        form = ExternalIntegrationForm(
            data=self.form_data(**{
                form_field_name("ONLYOFFICE", "server_url"): (
                    "http://localhost:8080"
                ),
            }),
            user=self.system_admin,
        )

        self.assertTrue(form.is_valid(), form.errors)

    # -- test de connexion -------------------------------------------

    def test_connection_ok_updates_status(self):
        integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "abc"}),
            is_active=True,
        )
        integration.connection_status = self.error
        integration.save()

        with patch.object(
            connection_test, "_get", return_value=(200, "true")
        ) as get:
            result = connection_test.test_connection(integration)

        self.assertTrue(result.ok)
        get.assert_called_once()
        self.assertEqual(
            get.call_args.args[0], "https://oo.example.com/healthcheck"
        )

        connection_test.apply_result(integration, result)
        integration.refresh_from_db()
        self.assertEqual(integration.connection_status, self.connected)

    def test_connection_failure_sets_error_status(self):
        integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "abc"}),
        )

        with patch.object(
            connection_test, "_get", side_effect=ValueError("injoignable")
        ):
            result = connection_test.test_connection(integration)

        self.assertFalse(result.ok)
        connection_test.apply_result(integration, result)
        integration.refresh_from_db()
        self.assertEqual(integration.connection_status, self.error)

    def test_missing_parameter_is_a_failure(self):
        result = connection_test.test_connection(
            self.make(environment=self.environment)
        )

        self.assertFalse(result.ok)

    def test_client_admin_can_test_global_without_changing_its_status(self):
        from apps.core.models import ClientEnvironmentMembership

        client_admin = User.objects.create(
            company=self.company,
            email="params-client-admin@example.com",
            first_name="Client",
            last_name="Admin",
        )
        ClientEnvironmentMembership.objects.create(
            user=client_admin,
            client_environment=self.environment,
            is_client_admin=True,
        )
        global_integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "abc"}),
        )
        url = reverse(
            "integrations:test", kwargs={"pk": global_integration.pk}
        )

        self.client.force_login(client_admin)
        with patch.object(
            connection_test, "_get", side_effect=ValueError("injoignable")
        ):
            response = self.client.post(url)

        self.assertEqual(response.status_code, 302)
        global_integration.refresh_from_db()
        # Un échec observé par un client ne coupe pas le service global.
        self.assertEqual(global_integration.connection_status, self.connected)

        # Sans droit de consultation : aucun accès.
        outsider = User.objects.create(
            company=self.company,
            email="params-outsider@example.com",
            first_name="Sans",
            last_name="Droit",
        )
        self.client.force_login(outsider)
        self.assertIn(self.client.post(url).status_code, (403, 404))

    def test_system_admin_test_updates_status(self):
        integration = self.make(
            configuration={"server_url": "https://oo.example.com"},
            encrypted_secrets=encrypt_secrets({"jwt_secret": "abc"}),
        )

        self.client.force_login(self.system_admin)
        with patch.object(
            connection_test, "_get", side_effect=ValueError("injoignable")
        ):
            response = self.client.post(
                reverse("integrations:test", kwargs={"pk": integration.pk})
            )

        self.assertEqual(response.status_code, 302)
        integration.refresh_from_db()
        self.assertEqual(integration.connection_status, self.error)

    # -- affichage des réglages serveur --------------------------

    @override_settings(
        ONLYOFFICE_URL="https://from-settings.example.com",
        ONLYOFFICE_JWT_SECRET="server-secret",
    )
    def test_global_form_shows_effective_server_url(self):
        integration = self.make()

        form = ExternalIntegrationForm(
            instance=integration, user=self.system_admin
        )
        name = form_field_name("ONLYOFFICE", "server_url")

        self.assertEqual(
            form.initial[name], "https://from-settings.example.com"
        )

        secret = str(form[form_field_name("ONLYOFFICE", "jwt_secret")])
        self.assertNotIn("server-secret", secret)
        self.assertIn("configuration du serveur", secret)

    @override_settings(
        ONLYOFFICE_URL="https://from-settings.example.com",
        ONLYOFFICE_JWT_SECRET="server-secret",
    )
    def test_client_form_never_shows_server_settings(self):
        integration = self.make(environment=self.environment)

        form = ExternalIntegrationForm(
            instance=integration, user=self.system_admin
        )

        self.assertNotIn(
            form_field_name("ONLYOFFICE", "server_url"), form.initial
        )
