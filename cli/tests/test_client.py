import unittest
from unittest.mock import patch

import httpx

from nexus_cli.client import request


class TokenRefreshTests(unittest.TestCase):
    def test_expired_access_token_is_refreshed_and_request_retried(self):
        config = {
            "api_url": "http://localhost:8000",
            "access_token": "expired-access",
            "refresh_token": "valid-refresh",
        }
        responses = [
            httpx.Response(401, json={"detail": "expired"}),
            httpx.Response(200, json={"access": "fresh-access"}),
            httpx.Response(200, json=[{"id": "job"}]),
        ]

        with (
            patch("nexus_cli.client.load_config", return_value=config),
            patch("nexus_cli.client.save_config") as save_config,
            patch("nexus_cli.client.httpx.request", side_effect=responses) as send,
        ):
            result = request("GET", "/api/research/")

        self.assertEqual(result, [{"id": "job"}])
        self.assertEqual(config["access_token"], "fresh-access")
        save_config.assert_called_once_with(config)
        self.assertEqual(send.call_count, 3)
        self.assertEqual(send.call_args_list[1].kwargs["json"], {"refresh": "valid-refresh"})
        self.assertEqual(
            send.call_args_list[2].kwargs["headers"]["Authorization"],
            "Bearer fresh-access",
        )
