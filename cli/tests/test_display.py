import unittest
from io import StringIO

from rich.console import Console

from nexus_cli.main import display_report


class ReportDisplayTests(unittest.TestCase):
    def test_report_is_rendered_as_text_with_a_source_table(self):
        output = StringIO()
        display_report(
            {
                "research_id": "job-id",
                "title": "Research report: Robotics",
                "content_markdown": "# Robotics\n\nFinding [S1].",
                "sources": [{
                    "label": "S1",
                    "title": "Robotics overview",
                    "domain": "example.org",
                    "url": "https://example.org/robotics",
                }],
            },
            Console(file=output, width=100, force_terminal=False),
        )

        rendered = output.getvalue()
        self.assertIn("Research report: Robotics", rendered)
        self.assertIn("Robotics overview", rendered)
        self.assertIn("https://example.org/robotics", rendered)
        self.assertNotIn("'research_id':", rendered)

    def test_empty_sources_are_explicit(self):
        output = StringIO()
        display_report(
            {
                "title": "Research report: AI",
                "content_markdown": "# AI\n\nNo sources.",
                "sources": [],
            },
            Console(file=output, width=100, force_terminal=False),
        )
        self.assertIn("No web sources were retrieved", output.getvalue())
