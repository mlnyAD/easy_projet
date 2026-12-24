from datetime import date

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.projects.models import Project, ProjectMembership
from apps.tasks.models import Task, TaskDependency
from apps.users.models import User
from apps.work.models import WorkPackage


@override_settings(DEV_AUTO_LOGIN=False)
class TaskReschedulingTests(TestCase):
    """
    Replanification d'une tâche depuis le Gantt.

    Chaîne de test : T1 -FS-> T2 -FS-> T3 dans un lot du 1er au 30
    septembre, dans un projet du 1er au 30 septembre.
    """

    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société replanification")
        cls.environment = ClientEnvironment.objects.create(company=company)

        cls.admin = User.objects.create(
            company=company,
            email="resched-admin@example.com",
            first_name="Chef",
            last_name="Admin",
            is_system_admin=True,
        )
        cls.member = User.objects.create(
            company=company,
            email="resched-member@example.com",
            first_name="Simple",
            last_name="Membre",
        )

        project_status = CatalogValue.objects.create(
            catalog_type=CatalogType.objects.create(
                code="TEST_RESCHED_PROJECT_STATUS", label="Statut projet"
            ),
            code="IN_PROGRESS",
            label="En cours",
            sort_order=10,
        )
        wp_status = CatalogValue.objects.create(
            catalog_type=CatalogType.objects.create(
                code="TEST_RESCHED_WP_STATUS", label="Statut lot"
            ),
            code="IN_PROGRESS",
            label="En cours",
            sort_order=10,
        )
        task_status_type = CatalogType.objects.create(
            code="TASK_STATUS", label="Statut tâche"
        )
        cls.status_in_progress = CatalogValue.objects.create(
            catalog_type=task_status_type,
            code="IN_PROGRESS",
            label="En cours",
            sort_order=20,
            is_default=True,
        )
        cls.status_done = CatalogValue.objects.create(
            catalog_type=task_status_type,
            code="DONE",
            label="Terminée",
            sort_order=40,
        )

        cls.project = Project.objects.create(
            company=company,
            client_environment=cls.environment,
            reference="PRJ-RESCHED",
            name="Projet replanification",
            status=project_status,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 30),
        )
        cls.work_package = WorkPackage.objects.create(
            project=cls.project,
            status=wp_status,
            name="Lot replanification",
            start_date=date(2026, 9, 1),
            end_date=date(2026, 9, 30),
        )

        def make_task(name, start, end, status=None):
            return Task.objects.create(
                work_package=cls.work_package,
                status=status or cls.status_in_progress,
                name=name,
                start_date=start,
                end_date=end,
                planned_workload_hours=40,
            )

        cls.t1 = make_task("T1", date(2026, 9, 1), date(2026, 9, 5))
        cls.t2 = make_task("T2", date(2026, 9, 6), date(2026, 9, 10))
        cls.t3 = make_task("T3", date(2026, 9, 11), date(2026, 9, 15))

        for pred, succ in ((cls.t1, cls.t2), (cls.t2, cls.t3)):
            TaskDependency.objects.create(
                predecessor=pred,
                successor=succ,
                dependency_type=TaskDependency.DependencyType.FINISH_TO_START,
                lag_days=0,
            )

    def setUp(self):
        self.client.force_login(self.admin)

    def post(self, task, start, end, **extra):
        return self.client.post(
            reverse("planning:task-reschedule", args=[task.pk]),
            {"start_date": start, "end_date": end, **extra},
        )

    def dates(self, task):
        task.refresh_from_db()
        return task.start_date, task.end_date

    # ------------------------------------------------------------------

    def test_preview_changes_nothing(self):
        response = self.post(self.t1, "2026-09-03", "2026-09-08")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["applied"])
        self.assertEqual(
            self.dates(self.t1), (date(2026, 9, 1), date(2026, 9, 5))
        )

    def test_move_pushes_successors_and_keeps_workload(self):
        response = self.post(
            self.t1, "2026-09-03", "2026-09-08", commit="1"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["applied"])
        self.assertEqual(
            self.dates(self.t1), (date(2026, 9, 3), date(2026, 9, 8))
        )
        # FS : T2 démarre à la fin de T1 (8 sept.), durée conservée (4 j).
        self.assertEqual(
            self.dates(self.t2), (date(2026, 9, 8), date(2026, 9, 12))
        )
        self.assertEqual(
            self.dates(self.t3), (date(2026, 9, 12), date(2026, 9, 16))
        )
        self.t1.refresh_from_db()
        self.assertEqual(self.t1.planned_workload_hours, 40)

    def test_moving_earlier_does_not_pull_successors(self):
        self.post(self.t1, "2026-08-30", "2026-09-03", commit="1")

        self.assertEqual(
            self.dates(self.t2), (date(2026, 9, 6), date(2026, 9, 10))
        )

    def test_resize_changes_only_the_edge(self):
        self.post(self.t2, "2026-09-06", "2026-09-12", commit="1")

        self.assertEqual(
            self.dates(self.t2), (date(2026, 9, 6), date(2026, 9, 12))
        )
        self.assertEqual(
            self.dates(self.t3), (date(2026, 9, 12), date(2026, 9, 16))
        )

    def test_done_task_cannot_be_moved(self):
        Task.objects.filter(pk=self.t1.pk).update(status=self.status_done)

        response = self.post(self.t1, "2026-09-03", "2026-09-08", commit="1")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            self.dates(self.t1), (date(2026, 9, 1), date(2026, 9, 5))
        )

    def test_done_successor_is_not_shifted_and_warns(self):
        Task.objects.filter(pk=self.t2.pk).update(status=self.status_done)

        response = self.post(self.t1, "2026-09-03", "2026-09-08", commit="1")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["warnings"])
        self.assertEqual(
            self.dates(self.t2), (date(2026, 9, 6), date(2026, 9, 10))
        )
        self.assertEqual(
            self.dates(self.t3), (date(2026, 9, 11), date(2026, 9, 15))
        )

    def test_end_before_start_is_refused(self):
        response = self.post(self.t1, "2026-09-08", "2026-09-03", commit="1")

        self.assertEqual(response.status_code, 400)

    def test_invalid_date_is_refused(self):
        response = self.post(self.t1, "pas-une-date", "2026-09-03")

        self.assertEqual(response.status_code, 400)

    def test_overflow_requires_confirmation_then_extends_work_package_and_project(self):
        refused = self.post(
            self.t3, "2026-09-25", "2026-10-05", commit="1"
        )

        self.assertEqual(refused.status_code, 409)
        self.assertEqual(
            self.dates(self.t3), (date(2026, 9, 11), date(2026, 9, 15))
        )

        preview = self.post(self.t3, "2026-09-25", "2026-10-05")
        kinds = {e["kind"] for e in preview.json()["extensions"]}
        self.assertEqual(kinds, {"work_package", "project"})

        accepted = self.post(
            self.t3, "2026-09-25", "2026-10-05", commit="1", extend="1"
        )

        self.assertEqual(accepted.status_code, 200)
        self.work_package.refresh_from_db()
        self.project.refresh_from_db()
        self.assertEqual(self.work_package.end_date, date(2026, 10, 5))
        self.assertEqual(self.project.end_date, date(2026, 10, 5))
        self.assertEqual(self.work_package.start_date, date(2026, 9, 1))

    def test_member_without_admin_rights_is_refused(self):
        ProjectMembership.objects.create(
            project=self.project,
            user=self.member,
            role=CatalogValue.objects.create(
                catalog_type=CatalogType.objects.create(
                    code="USER_PROJECT_ROLE", label="Rôle"
                ),
                code="USER",
                label="Utilisateur",
                sort_order=10,
            ),
            access_level=CatalogValue.objects.create(
                catalog_type=CatalogType.objects.create(
                    code="USER_LEVEL_ACCESS", label="Niveau"
                ),
                code="STANDARD",
                label="Standard",
                sort_order=10,
            ),
        )
        self.client.force_login(self.member)

        response = self.post(self.t1, "2026-09-03", "2026-09-08", commit="1")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.dates(self.t1), (date(2026, 9, 1), date(2026, 9, 5))
        )

    def test_unknown_or_inaccessible_task_is_404(self):
        outsider = User.objects.create(
            company=self.admin.company,
            email="resched-outsider@example.com",
            first_name="Hors",
            last_name="Périmètre",
        )
        self.client.force_login(outsider)

        response = self.post(self.t1, "2026-09-03", "2026-09-08", commit="1")

        self.assertEqual(response.status_code, 404)

    def test_get_is_not_allowed(self):
        response = self.client.get(
            reverse("planning:task-reschedule", args=[self.t1.pk])
        )

        self.assertEqual(response.status_code, 405)


    # ------------------------------------------------------------------
    # Affichage du Gantt
    # ------------------------------------------------------------------

    def gantt(self):
        return self.client.get(
            reverse("planning:home"),
            {
                "state_date": "2026-09-10",
                "date_from": "2026-09-01",
                "date_to": "2026-09-30",
            },
        )

    def test_gantt_marks_task_bars_as_reschedulable_for_an_administrator(self):
        response = self.gantt()

        self.assertContains(response, "data-reschedulable", count=3)
        self.assertContains(response, 'data-start="2026-09-01"')
        self.assertContains(response, "data-period-days=\"30\"")
        self.assertContains(response, "gantt-reschedule-dialog")

    def test_gantt_does_not_offer_done_tasks(self):
        Task.objects.filter(pk=self.t1.pk).update(status=self.status_done)

        response = self.gantt()

        self.assertContains(response, "data-reschedulable", count=2)

    def test_gantt_is_read_only_for_a_standard_member(self):
        ProjectMembership.objects.create(
            project=self.project,
            user=self.member,
            role=CatalogValue.objects.create(
                catalog_type=CatalogType.objects.create(
                    code="USER_PROJECT_ROLE", label="Rôle"
                ),
                code="USER",
                label="Utilisateur",
                sort_order=10,
            ),
            access_level=CatalogValue.objects.create(
                catalog_type=CatalogType.objects.create(
                    code="USER_LEVEL_ACCESS", label="Niveau"
                ),
                code="STANDARD",
                label="Standard",
                sort_order=10,
            ),
        )
        self.client.force_login(self.member)

        response = self.gantt()

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-gantt-bar")
        self.assertNotContains(response, "data-reschedulable")


    def test_dependency_layer_does_not_capture_the_mouse(self):
        # Régression : la couche SVG des dépendances couvre tout le Gantt ;
        # si elle capte la souris, les barres ne reçoivent plus rien.
        response = self.gantt()

        content = response.content.decode()
        start = content.index("dependencyLayer.style.pointerEvents")
        self.assertIn('"none"', content[start:start + 120])

    # ------------------------------------------------------------------
    # Menu contextuel (lot 3)
    # ------------------------------------------------------------------

    def test_gantt_rows_carry_context_menu_entries(self):
        response = self.gantt()

        self.assertContains(response, "data-context-open-url", count=5)
        self.assertContains(response, "data-context-add-url")
        self.assertContains(response, "data-context-parent-url")
        self.assertContains(response, "gantt_context_menu.js")

    def test_task_creation_form_prefills_dates_from_query(self):
        response = self.client.get(
            reverse("tasks:create"),
            {
                "work_package": str(self.t1.work_package_id),
                "initial_start_date": "2026-09-12",
                "start_date": "2026-09-12",
                "end_date": "not-a-date",
            },
        )

        self.assertEqual(response.status_code, 200)
        initial = response.context["form"].initial
        self.assertEqual(str(initial["start_date"]), "2026-09-12")
        self.assertEqual(str(initial["initial_start_date"]), "2026-09-12")
        self.assertNotIn("end_date", initial)
