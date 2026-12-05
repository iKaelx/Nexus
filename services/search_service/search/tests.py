from unittest.mock import patch

import json
import os
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from .providers import search_web


class MockSearchTests(TestCase):
    @patch.dict('os.environ', {'SEARCH_PROVIDER': 'mock'}, clear=False)
    def test_mock_search_does_not_invent_sources(self):
        response = APIClient().post('/api/search/', {
            'queries': ['robotics languages'],
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['provider'], 'mock')
        self.assertEqual(response.data['results'], [])

    def test_invalid_queries_are_rejected(self):
        response = APIClient().post(
            '/api/search/',
            {'queries': [1, None]},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    @patch('search.providers.urlopen')
    def test_tavily_results_are_normalized_and_deduplicated(self, urlopen_mock):
        response = Mock()
        response.read.return_value = json.dumps({
            'results': [
                {
                    'title': 'AI overview',
                    'url': 'https://research.example.org/ai',
                    'content': 'Summary',
                    'raw_content': 'Full page text',
                },
                {
                    'title': 'Duplicate',
                    'url': 'https://research.example.org/ai',
                    'content': 'Duplicate text',
                },
                {
                    'title': 'Invalid URL',
                    'url': 'javascript:alert(1)',
                    'content': 'Not a valid source',
                },
            ],
        }).encode()
        urlopen_mock.return_value.__enter__.return_value = response

        with patch.dict(os.environ, {'SEARCH_PROVIDER': 'tavily', 'TAVILY_API_KEY': 'test-key'}):
            provider, results = search_web(['AI'])

        self.assertEqual(provider, 'tavily')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['content'], 'Full page text')
        self.assertEqual(results[0]['domain'], 'research.example.org')
