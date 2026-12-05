from django.test import TestCase
from rest_framework.test import APIClient


class ReportAPITests(TestCase):
    def test_create_and_retrieve_report(self):
        research_id = 'e4d63364-4b07-4d6c-8a48-6d3bc7d79db7'
        payload = {
            'research_id': research_id,
            'title': 'Research report: AI',
            'executive_summary': 'One sourced excerpt.',
            'content_markdown': '## Findings\n\nA claim [S1].',
            'sources': [{'label': 'S1', 'url': 'https://example.org/ai'}],
        }
        client = APIClient()
        created = client.post('/api/reports/', payload, format='json')
        self.assertEqual(created.status_code, 201)

        retrieved = client.get(f'/api/reports/{research_id}/')
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.data['content_markdown'], payload['content_markdown'])
        self.assertEqual(retrieved.data['sources'], payload['sources'])
