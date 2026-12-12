import unittest
from unittest.mock import patch

from typer.testing import CliRunner

from nexus_cli.main import app


class ResearchCommandTests(unittest.TestCase):
    @patch("nexus_cli.main.console.print")
    @patch("nexus_cli.main.request", return_value={
        "id": "job-id",
        "status": "PENDING",
        "progress": 0,
    })
    def test_unquoted_multiword_question_is_joined(self, request, _print):
        result = CliRunner().invoke(
            app,
            ["research", "AI", "Agents", "--depth", "quick"],
        )

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(request.call_args.kwargs["payload"]["query"], "AI Agents")


class OpenCommandTests(unittest.TestCase):
    @patch("nexus_cli.main.console.print")
    @patch("nexus_cli.main.api_url", return_value="http://localhost:8000")
    @patch("nexus_cli.main.webbrowser.open", return_value=True)
    def test_open_job_in_browser(self, browser_open, _api_url, _print):
        result = CliRunner().invoke(app, ["open", "job-id"])

        self.assertEqual(result.exit_code, 0, result.output)
        browser_open.assert_called_once_with("http://localhost:8000/research/job-id/")

