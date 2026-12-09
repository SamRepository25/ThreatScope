import unittest

from app.keep_alive import app


class HealthEndpointTests(unittest.TestCase):
    def test_health_endpoint_returns_ok(self):
        response = app.test_client().get("/healthz")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"status": "ok", "service": "ThreatScope"},
        )

    def test_root_endpoint_remains_available(self):
        response = app.test_client().get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("ThreatScope", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
