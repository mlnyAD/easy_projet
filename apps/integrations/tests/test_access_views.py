



from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.integrations.models import ExternalIntegration
from apps.projects.models import Project, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class ExternalIntegrationAccessViewTests(TestCase):
    """
    Tests HTTP du cloisonnement des intégrations externes.
    """

    @classmethod
    def setUpTestData(cls):
        # --------------------------------------------------------------
        # Sociétés / environnements
        # --------------------------------------------------------------

        cls.company_a = Company.objects.create(
            name="Société A - Intégrations HTTP",
        )
        cls.environment_a = ClientEnvironment.objects.create(
            company=cls.company_a,
        )

        cls.company_b = Company.objects.create(
            name="Société B - Intégrations HTTP",
        )
        cls.environment_b = ClientEnvironment.objects.create(
            company=cls.company_b,
        )

        # --------------------------------------------------------------
        # Catalogues projet
        # --------------------------------------------------------------

        cls.project_status_catalog = CatalogType.objects.create(
            code="PROJECT_STATUS",
            label="Statut projet",
        )

        cls.project_status = CatalogValue.objects.create(
            catalog_type=cls.project_status_catalog,
            code="IN_PROGRESS",
            label="En cours",
            sort_order=10,
        )

        cls.project_role_catalog = CatalogType.objects.create(
            code="USER_PROJECT_ROLE",
            label="Rôles projet",
        )

        cls.project_manager_role = CatalogValue.objects.create(
            catalog_type=cls.project_role_catalog,
            code="PROJECT_MANAGER",
            label="Chef de projet",
            sort_order=10,
        )

        cls.access_level_catalog = CatalogType.objects.create(
            code="USER_LEVEL_ACCESS",
            label="Niveaux d'accès",
        )

        cls.access_level = CatalogValue.objects.create(
            catalog_type=cls.access_level_catalog,
            code="STANDARD",
            label="Standard",
            sort_order=10,
        )

        # --------------------------------------------------------------
        # Catalogues intégrations
        # --------------------------------------------------------------

        cls.service_type_catalog = CatalogType.objects.create(
            code="INTEGRATION_SERVICE_TYPE",
            label="Type de service",
        )

        cls.service_type = CatalogValue.objects.create(
            catalog_type=cls.service_type_catalog,
            code="DOCUMENT",
            label="Document",
            sort_order=10,
        )

        cls.provider_catalog = CatalogType.objects.create(
            code="INTEGRATION_PROVIDER",
            label="Fournisseur",
        )

        cls.provider = CatalogValue.objects.create(
            catalog_type=cls.provider_catalog,
            code="TEST_PROVIDER",
            label="Fournisseur test",
            sort_order=10,
        )

        cls.status_catalog = CatalogType.objects.create(
            code="INTEGRATION_CONNECTION_STATUS",
            label="État de connexion",
        )

        cls.connection_status = CatalogValue.objects.create(
            catalog_type=cls.status_catalog,
            code="CONNECTED",
            label="Connecté",
            sort_order=10,
        )

        # --------------------------------------------------------------
        # Utilisateurs
        # --------------------------------------------------------------

        cls.system_admin = User.objects.create(
            company=cls.company_a,
            email="integration-http-system@example.com",
            first_name="System",
            last_name="Admin",
            is_system_admin=True,
        )

        cls.client_admin_a = User.objects.create(
            company=cls.company_a,
            email="integration-http-client-a@example.com",
            first_name="Client",
            last_name="Admin A",
        )

        cls.project_manager = User.objects.create(
            company=cls.company_a,
            email="integration-http-pm@example.com",
            first_name="Chef",
            last_name="Projet",
        )

        cls.standard_user = User.objects.create(
            company=cls.company_a,
            email="integration-http-user@example.com",
            first_name="Utilisateur",
            last_name="Standard",
        )

        # --------------------------------------------------------------
        # Appartenances aux environnements clients
        # --------------------------------------------------------------

        ClientEnvironmentMembership.objects.create(
            client_environment=cls.environment_a,
            user=cls.client_admin_a,
            is_client_admin=True,
            is_client_admin_responsible=True,
        )

        ClientEnvironmentMembership.objects.create(
            client_environment=cls.environment_a,
            user=cls.project_manager,
        )

        ClientEnvironmentMembership.objects.create(
            client_environment=cls.environment_a,
            user=cls.standard_user,
        )

        # --------------------------------------------------------------
        # Projet / rôle chef de projet
        # --------------------------------------------------------------

        cls.project_a = Project.objects.create(
            company=cls.company_a,
            reference="PRJ-INT-HTTP-A",
            name="Projet intégrations HTTP A",
            status=cls.project_status,
        )

        ProjectMembership.objects.create(
            project=cls.project_a,
            user=cls.project_manager,
            role=cls.project_manager_role,
            access_level=cls.access_level,
            is_project_manager_responsible=True,
        )

        # --------------------------------------------------------------
        # Intégrations A / B
        # --------------------------------------------------------------

        cls.integration_a = ExternalIntegration.objects.create(
            client_environment=cls.environment_a,
            service_type=cls.service_type,
            provider=cls.provider,
            connection_status=cls.connection_status,
            code="HTTP-A",
            name="Intégration HTTP A",
            priority=100,
        )

        cls.global_integration = ExternalIntegration.objects.create(
            client_environment=None,
            service_type=cls.service_type,
            provider=cls.provider,
            connection_status=cls.connection_status,
            code="HTTP-GLOBAL",
            name="Intégration HTTP globale",
            priority=100,
        )

        cls.integration_b = ExternalIntegration.objects.create(
            client_environment=cls.environment_b,
            service_type=cls.service_type,
            provider=cls.provider,
            connection_status=cls.connection_status,
            code="HTTP-B",
            name="Intégration HTTP B",
            priority=100,
        )

    def login(self, user):
        self.client.force_login(user)

    def valid_post_data(
        self,
        *,
        environment,
        code,
        name,
    ):
        data = {
            "scope": "global" if environment is None else "client",
            "service_type": str(self.service_type.pk),
            "provider": str(self.provider.pk),
            "connection_status": str(
                self.connection_status.pk
            ),
            "code": code,
            "name": name,
            "priority": "100",
            "is_active": "on",
        }

        if environment is not None:
            data["client_environment"] = str(environment.pk)

        return data

    def list_names(self, response):
        return {
            row.source_object.name
            for row in response.context["list_view"].rows
        }

    # ------------------------------------------------------------------
    # SYSTEM_ADMIN
    # ------------------------------------------------------------------

    def test_system_admin_list_shows_everything_with_scope(self):
        self.login(self.system_admin)

        response = self.client.get(reverse("integrations:list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.list_names(response),
            {
                self.global_integration.name,
                self.integration_a.name,
                self.integration_b.name,
            },
        )
        self.assertContains(response, "Globale")
        self.assertContains(response, "Personnalisée")

        identifiers = [
            column.identifier
            for column in response.context["list_view"].columns
        ]
        self.assertIn("scope_display", identifiers)
        self.assertIn("client_display", identifiers)

    def test_system_admin_list_is_sorted_by_client(self):
        self.login(self.system_admin)

        response = self.client.get(reverse("integrations:list"))

        names = [
            row.source_object.name
            for row in response.context["list_view"].rows
        ]

        self.assertEqual(
            names,
            [
                self.global_integration.name,
                self.integration_a.name,
                self.integration_b.name,
            ],
        )

    def test_client_filter_limits_the_list(self):
        self.login(self.system_admin)

        response = self.client.get(
            reverse("integrations:list"),
            {"client": str(self.environment_b.pk)},
        )

        self.assertEqual(
            self.list_names(response),
            {self.integration_b.name},
        )

    def test_system_admin_chooses_global_scope(self):
        self.login(self.system_admin)

        response = self.client.get(reverse("integrations:create"))

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(
            [value for value, _ in form.fields["scope"].choices],
            ["global", "client"],
        )

        response = self.client.post(
            reverse("integrations:create"),
            data=self.valid_post_data(
                environment=None,
                code="NEW-GLOBAL",
                name="Nouvelle globale",
            ),
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            ExternalIntegration.objects.filter(
                client_environment__isnull=True,
                code="NEW_GLOBAL",
            ).exists()
        )

    def test_system_admin_chooses_client_scope(self):
        self.login(self.system_admin)

        response = self.client.post(
            reverse("integrations:create"),
            data=self.valid_post_data(
                environment=self.environment_b,
                code="NEW-B",
                name="Nouvelle B",
            ),
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            ExternalIntegration.objects.filter(
                client_environment=self.environment_b,
                code="NEW_B",
            ).exists()
        )

    def test_client_scope_requires_a_client(self):
        self.login(self.system_admin)

        data = self.valid_post_data(
            environment=self.environment_b,
            code="NO-CLIENT",
            name="Sans client",
        )
        del data["client_environment"]

        response = self.client.post(
            reverse("integrations:create"),
            data=data,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "client_environment",
            response.context["form"].errors,
        )

    def test_system_admin_updates_any_integration(self):
        self.login(self.system_admin)

        for integration in (
            self.global_integration,
            self.integration_b,
        ):
            response = self.client.get(
                reverse(
                    "integrations:update",
                    kwargs={"pk": integration.pk},
                )
            )

            self.assertEqual(response.status_code, 200)

    def test_system_admin_can_change_scope_on_update(self):
        self.login(self.system_admin)

        url = reverse(
            "integrations:update",
            kwargs={"pk": self.integration_b.pk},
        )

        response = self.client.get(url)
        self.assertEqual(
            response.context["form"].initial["scope"],
            "client",
        )
        self.assertFalse(
            response.context["form"].fields["scope"].disabled
        )

        # Client -> globale
        data = self.valid_post_data(
            environment=None,
            code="HTTP-B",
            name="Intégration HTTP B",
        )
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.integration_b.refresh_from_db()
        self.assertIsNone(self.integration_b.client_environment_id)

        # Globale -> client
        data = self.valid_post_data(
            environment=self.environment_a,
            code="HTTP-B",
            name="Intégration HTTP B",
        )
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.integration_b.refresh_from_db()
        self.assertEqual(
            self.integration_b.client_environment_id,
            self.environment_a.pk,
        )

    # ------------------------------------------------------------------
    # CLIENT_ADMIN
    # ------------------------------------------------------------------

    def test_client_admin_sees_global_read_only_and_own(self):
        self.login(self.client_admin_a)

        response = self.client.get(reverse("integrations:list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.list_names(response),
            {
                self.global_integration.name,
                self.integration_a.name,
            },
        )

        rows = {
            row.source_object.pk: row.source_object
            for row in response.context["list_view"].rows
        }

        self.assertFalse(rows[self.global_integration.pk].can_edit)
        self.assertTrue(rows[self.integration_a.pk].can_edit)
        self.assertContains(response, "lecture seule")

    def test_client_admin_only_offered_client_scope(self):
        self.login(self.client_admin_a)

        response = self.client.get(reverse("integrations:create"))

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(
            [value for value, _ in form.fields["scope"].choices],
            ["client"],
        )
        self.assertEqual(
            list(form.fields["client_environment"].queryset),
            [self.environment_a],
        )
        self.assertEqual(
            form.initial["client_environment"],
            self.environment_a.pk,
        )

    def test_client_admin_can_create_in_own_environment(self):
        self.login(self.client_admin_a)

        response = self.client.post(
            reverse("integrations:create"),
            data=self.valid_post_data(
                environment=self.environment_a,
                code="NEW-A",
                name="Nouvelle intégration A",
            ),
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            ExternalIntegration.objects.filter(
                client_environment=self.environment_a,
                code="NEW_A",
            ).exists()
        )

    def test_client_admin_cannot_create_global(self):
        self.login(self.client_admin_a)

        response = self.client.post(
            reverse("integrations:create"),
            data=self.valid_post_data(
                environment=None,
                code="FORGED-GLOBAL",
                name="Globale forgée",
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            ExternalIntegration.objects.filter(
                code="FORGED_GLOBAL",
            ).exists()
        )

    def test_client_admin_cannot_create_in_foreign_environment(self):
        self.login(self.client_admin_a)

        response = self.client.post(
            reverse("integrations:create"),
            data=self.valid_post_data(
                environment=self.environment_b,
                code="FORGED-B",
                name="Intégration forgée B",
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            ExternalIntegration.objects.filter(
                code="FORGED_B",
            ).exists()
        )

    def test_client_admin_update_rights(self):
        self.login(self.client_admin_a)

        own = self.client.get(
            reverse(
                "integrations:update",
                kwargs={"pk": self.integration_a.pk},
            )
        )
        self.assertEqual(own.status_code, 200)

        # Une intégration globale s'ouvre en lecture seule.
        url = reverse(
            "integrations:update",
            kwargs={"pk": self.global_integration.pk},
        )
        glob = self.client.get(url)
        self.assertEqual(glob.status_code, 200)
        self.assertTrue(glob.context["form_view"].is_readonly)
        form = glob.context["form"]
        self.assertEqual(form.initial["scope"], "global")
        self.assertIn(
            "global",
            [value for value, _ in form.fields["scope"].choices],
        )
        self.assertContains(glob, 'value="global" selected')
        self.assertContains(glob, "Tester la connexion")
        self.assertEqual(
            self.client.post(
                url,
                self.valid_post_data(
                    environment=None,
                    code="HTTP-GLOBAL",
                    name="Modifiée",
                ),
            ).status_code,
            403,
        )
        self.global_integration.refresh_from_db()
        self.assertNotEqual(self.global_integration.name, "Modifiée")

        foreign = self.client.get(
            reverse(
                "integrations:update",
                kwargs={"pk": self.integration_b.pk},
            )
        )
        self.assertEqual(foreign.status_code, 404)

    def test_client_admin_cannot_make_own_integration_global(self):
        self.login(self.client_admin_a)

        response = self.client.post(
            reverse(
                "integrations:update",
                kwargs={"pk": self.integration_a.pk},
            ),
            self.valid_post_data(
                environment=None,
                code="HTTP-A",
                name="Intégration HTTP A",
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.integration_a.refresh_from_db()
        self.assertEqual(
            self.integration_a.client_environment_id,
            self.environment_a.pk,
        )

    def test_client_admin_client_filter_ignores_foreign_client(self):
        self.login(self.client_admin_a)

        response = self.client.get(
            reverse("integrations:list"),
            {"client": str(self.environment_b.pk)},
        )

        self.assertNotIn(
            self.integration_b.name,
            self.list_names(response),
        )

    # ------------------------------------------------------------------
    # Utilisateurs sans droit d'administration
    # ------------------------------------------------------------------

    def test_regular_users_have_no_access(self):
        for user in (self.project_manager, self.standard_user):
            self.login(user)

            for url in (
                reverse("integrations:list"),
                reverse("integrations:create"),
                reverse(
                    "integrations:update",
                    kwargs={"pk": self.integration_a.pk},
                ),
            ):
                self.assertIn(
                    self.client.get(url).status_code,
                    (403, 404),
                    (user, url),
                )

            self.client.logout()
