from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.employees.models import EmployeeProfile, Department
from apps.projects.models import Project
from apps.tasks.models import Task

User = get_user_model()


class DashboardAnalyticsReportsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            email="admin@test.com", password="testpass123", is_staff=True
        )
        dept = Department.objects.create(name="Engineering")
        cls.profile = EmployeeProfile.objects.get(user=cls.user)
        cls.profile.department = dept
        cls.profile.employee_id = "EMP001"
        cls.profile.save()
        Project.objects.create(
            name="Test Project", code="TP001", description="Test",
            owner=cls.profile, department=dept
        )

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)

    def test_analytics_page_200(self):
        resp = self.client.get(reverse("dashboard:analytics"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "workspace-card")

    def test_analytics_page_has_kpi_cards(self):
        resp = self.client.get(reverse("dashboard:analytics"))
        self.assertContains(resp, "workspace-card")

    def test_reports_page_200(self):
        resp = self.client.get(reverse("dashboard:reports"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "workspace-card")

    def test_reports_csv_export(self):
        resp = self.client.get(
            reverse("dashboard:reports_export_csv"), {"type": "task"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/csv")
        self.assertIn("attachment", resp["Content-Disposition"])

    def test_analytics_with_department_filter(self):
        dept = Department.objects.first()
        resp = self.client.get(
            reverse("dashboard:analytics"), {"department": dept.id}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "workspace-card")

    def test_reports_with_days_filter(self):
        resp = self.client.get(
            reverse("dashboard:reports"), {"days": "30"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "workspace-card")
