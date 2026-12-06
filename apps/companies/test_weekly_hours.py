from decimal import Decimal

from django.test import TestCase

from apps.companies.forms import CompanyForm
from apps.companies.models import Company


class CompanyWeeklyHoursTests(TestCase):
    def test_company_defaults_to_35_hours(self):
        company = Company.objects.create(name="Société test charge")
        company.refresh_from_db()
        self.assertEqual(company.weekly_working_hours, Decimal("35.00"))

    def test_form_accepts_and_saves_decimal_hours(self):
        form = CompanyForm(data={"name": "Société test", "weekly_working_hours": "37.50", "is_active": "on"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().weekly_working_hours, Decimal("37.50"))

    def test_form_rejects_non_positive_hours(self):
        for value in ("0", "-1"):
            with self.subTest(value=value):
                form = CompanyForm(data={"name": "Société test", "weekly_working_hours": value})
                self.assertFalse(form.is_valid())
                self.assertIn("weekly_working_hours", form.errors)

    def test_form_rejects_more_than_hours_in_a_week(self):
        form = CompanyForm(data={"name": "Société test", "weekly_working_hours": "169"})
        self.assertFalse(form.is_valid())
        self.assertIn("weekly_working_hours", form.errors)
