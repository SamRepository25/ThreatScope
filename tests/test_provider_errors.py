import unittest

import httpx
import requests
from telegram.error import RetryAfter

from app.utils.provider_errors import user_message_for_error


class ProviderErrorMessageTests(unittest.TestCase):
    def test_known_http_statuses_are_explained(self):
        expected = {
            403: "HTTP 403",
            404: "HTTP 404",
            429: "HTTP 429",
            500: "HTTP 500",
            502: "HTTP 502",
            503: "HTTP 503",
        }
        for status, fragment in expected.items():
            with self.subTest(status=status):
                response = requests.Response()
                response.status_code = status
                error = requests.HTTPError(response=response)
                self.assertIn(fragment, user_message_for_error(error))

    def test_timeout_and_connection_errors_are_actionable(self):
        self.assertIn("timed out", user_message_for_error(requests.Timeout()))
        self.assertIn("could not connect", user_message_for_error(httpx.ConnectError("offline")))

    def test_telegram_rate_limit_includes_retry_delay(self):
        message = user_message_for_error(RetryAfter(12))
        self.assertIn("12", message)
        self.assertIn("rate limiting", message)


if __name__ == "__main__":
    unittest.main()
