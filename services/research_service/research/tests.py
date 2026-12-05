from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.test import TestCase
from rest_framework.test import APIClient

from .tasks import execute_research_job
from .models import ResearchJob


def mocked_response(status_code, payload):
    request = httpx.Request('POST', 'http://testserver/')
    return httpx.Response(status_code, json=payload, request=request)


class ResearchJobTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=SimpleNamespace(id=101, is_authenticated=True))

    @patch('research.views.execute_research_job.delay')
    def test_create_and_list_job_for_authenticated_user(self, enqueue):
        response = self.client.post('/api/research/', {
            'query': 'Best robotics programming languages',
            'depth': 'standard',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'PENDING')
        enqueue.assert_called_once_with(response.data['id'])

        listed = self.client.get('/api/research/')
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(str(ResearchJob.objects.first().id), str(response.data['id']))

    def test_blank_question_is_rejected(self):
        response = self.client.post('/api/research/', {
            'query': '  ',
            'depth': 'quick',
        })
        self.assertEqual(response.status_code, 400)

    def test_cancel_job(self):
        job = ResearchJob.objects.create(
            user_id=101,
            query='Test cancellation',
            depth='quick',
        )
        response = self.client.post(f'/api/research/{job.id}/cancel/')
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, ResearchJob.Status.CANCELLED)

    def test_user_cannot_read_another_users_job(self):
        job = ResearchJob.objects.create(
            user_id=202,
            query='Private research',
            depth='deep',
        )
        response = self.client.get(f'/api/research/{job.id}/')
        self.assertEqual(response.status_code, 404)


class ResearchWorkflowTests(TestCase):
    @patch('httpx.post')
    def test_worker_completes_job_and_persists_cited_report(self, post):
        job = ResearchJob.objects.create(
            user_id=101,
            query='AI',
            depth='quick',
        )
        post.side_effect = [
            mocked_response(200, {
                'provider': 'tavily',
                'results': [{
                    'title': 'AI overview',
                    'url': 'https://research.example.org/ai',
                    'domain': 'research.example.org',
                    'snippet': 'A sourced excerpt about AI.',
                    'content': 'A sourced excerpt about AI.',
                }],
            }),
            mocked_response(201, {'research_id': str(job.id)}),
        ]

        execute_research_job.run(str(job.id))

        job.refresh_from_db()
        self.assertEqual(job.status, ResearchJob.Status.COMPLETED)
        self.assertEqual(job.progress, 100)
        self.assertEqual(job.sources.count(), 1)
        finding = job.findings.get()
        self.assertEqual(finding.source_references[0]['label'], 'S1')
        self.assertIn('[S1]', post.call_args_list[1].kwargs['json']['content_markdown'])

    @patch('httpx.post')
    def test_empty_search_results_complete_without_fabricated_sources(self, post):
        job = ResearchJob.objects.create(
            user_id=102,
            query='AI',
            depth='quick',
        )
        post.side_effect = [
            mocked_response(200, {'provider': 'mock', 'results': []}),
            mocked_response(201, {'research_id': str(job.id)}),
        ]

        execute_research_job.run(str(job.id))

        job.refresh_from_db()
        self.assertEqual(job.status, ResearchJob.Status.COMPLETED)
        self.assertEqual(job.sources.count(), 0)
        self.assertEqual(job.findings.count(), 0)
        self.assertIn(
            'No factual conclusions',
            post.call_args_list[1].kwargs['json']['content_markdown'],
        )
