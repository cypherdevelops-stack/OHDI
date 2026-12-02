from django.core.management import call_command
from django.test import TestCase


class OperationsTests(TestCase):
    def test_ping_endpoint_is_lightweight_and_public(self):
        response = self.client.get("/ping")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_endpoint_reports_database_and_operational_checks(self):
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["checks"]["database"], "ok")

    def test_operations_command_runs(self):
        call_command("check_operations")
