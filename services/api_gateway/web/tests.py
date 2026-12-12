import uuid
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework_simplejwt.tokens import AccessToken

from .report_render import render_markdown
from .research_client import ResearchClient, ResearchServiceError

JOB_ID = uuid.UUID('11111111-2222-3333-4444-555555555555')


def job(**overrides):
    data = {
        'id': str(JOB_ID),
        'query': 'How do heat pumps work?',
        'instructions': '',
        'depth': 'standard',
        'status': 'PENDING',
        'progress': 0,
        'created_at': '2026-12-12T10:00:00Z',
        'started_at': None,
        'completed_at': None,
        'error_message': '',
        'subtasks': [],
    }
    data.update(overrides)
    return data


class AuthPagesTests(TestCase):
    def test_dashboard_requires_login(self):
        response = self.client.get('/')
        self.assertRedirects(response, '/login/?next=/', fetch_redirect_response=False)

    def test_register_creates_user_and_signs_in(self):
        with patch('web.views.ResearchClient') as client_class:
            client_class.return_value.list_jobs.return_value = []
            response = self.client.post('/register/', {
                'username': 'webuser',
                'email': 'web@example.com',
                'password1': 'a-strong-passphrase',
                'password2': 'a-strong-passphrase',
            }, follow=True)
        self.assertTrue(User.objects.filter(username='webuser').exists())
        self.assertTrue(response.context['user'].is_authenticated)

    def test_register_rejects_duplicate_email(self):
        User.objects.create_user('first', 'taken@example.com', 'password')
        response = self.client.post('/register/', {
            'username': 'second',
            'email': 'taken@example.com',
            'password1': 'a-strong-passphrase',
            'password2': 'a-strong-passphrase',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='second').exists())

    def test_cli_account_can_sign_in_to_gui(self):
        User.objects.create_user('cliuser', 'cli@example.com', 'strong-password')
        response = self.client.post('/login/', {'username': 'cliuser', 'password': 'strong-password'})
        self.assertRedirects(response, '/', fetch_redirect_response=False)

    def test_logout_requires_post(self):
        user = User.objects.create_user('u', 'u@example.com', 'strong-password')
        self.client.force_login(user)
        response = self.client.post('/logout/')
        self.assertRedirects(response, '/login/', fetch_redirect_response=False)


@patch('web.views.ResearchClient')
class ResearchPagesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('researcher', 'r@example.com', 'strong-password')
        self.client.force_login(self.user)

    def test_new_research_page_shows_recent_jobs(self, client_class):
        client_class.return_value.list_jobs.return_value = [job(id=str(uuid.uuid4())) for _ in range(5)]
        response = self.client.get('/')
        self.assertContains(response, 'What do you want to find out?')
        self.assertEqual(len(response.context['recent']), 3)

    def test_new_research_prefills_question(self, client_class):
        client_class.return_value.list_jobs.return_value = []
        response = self.client.get('/?q=Ask+again&depth=deep')
        self.assertContains(response, 'Ask again</textarea>')
        self.assertEqual(response.context['selected_depth'], 'deep')

    def test_submit_research_redirects_to_job(self, client_class):
        client_class.return_value.create_job.return_value = job()
        response = self.client.post('/', {'query': '  How do heat pumps work?  ', 'depth': 'quick'})
        self.assertRedirects(response, f'/research/{JOB_ID}/', fetch_redirect_response=False)
        client_class.return_value.create_job.assert_called_once_with('How do heat pumps work?', 'quick')

    def test_submit_rejects_invalid_depth(self, client_class):
        client_class.return_value.list_jobs.return_value = []
        response = self.client.post('/', {'query': 'Question', 'depth': 'extreme'})
        self.assertEqual(response.status_code, 200)
        client_class.return_value.create_job.assert_not_called()

    def test_library_lists_and_filters_jobs(self, client_class):
        client_class.return_value.list_jobs.return_value = [
            job(id=str(uuid.uuid4()), query='Heat pumps', status='SEARCHING', progress=40),
            job(id=str(uuid.uuid4()), query='Batteries', status='COMPLETED', progress=100),
            job(id=str(uuid.uuid4()), query='Soil', status='FAILED'),
        ]
        response = self.client.get('/library/')
        self.assertContains(response, 'Heat pumps')
        self.assertContains(response, '40%')
        self.assertTrue(response.context['has_active_jobs'])

        response = self.client.get('/library/?show=completed')
        self.assertEqual([j['query'] for j in response.context['jobs']], ['Batteries'])

        response = self.client.get('/library/?q=soil')
        self.assertEqual([j['query'] for j in response.context['jobs']], ['Soil'])

    def test_library_shows_service_error(self, client_class):
        client_class.return_value.list_jobs.side_effect = ResearchServiceError('Service down')
        response = self.client.get('/library/')
        self.assertContains(response, 'Service down')

    def test_running_job_shows_progress_steps_and_cancel(self, client_class):
        client_class.return_value.get_job.return_value = job(status='SEARCHING', progress=30)
        response = self.client.get(f'/research/{JOB_ID}/')
        self.assertEqual(response.context['tab'], 'progress')
        self.assertContains(response, 'width: 30%')
        self.assertContains(response, 'Cancel research')
        states = [step['state'] for step in response.context['steps']]
        self.assertEqual(states, ['done', 'current', 'upcoming', 'upcoming', 'upcoming'])
        client_class.return_value.get_report.assert_not_called()

    def test_report_tab_is_unavailable_until_ready(self, client_class):
        client_class.return_value.get_job.return_value = job(status='SEARCHING', progress=30)
        response = self.client.get(f'/research/{JOB_ID}/?tab=report')
        self.assertEqual(response.context['tab'], 'progress')

    def test_failed_job_marks_where_it_stopped(self, client_class):
        client_class.return_value.get_job.return_value = job(status='FAILED', progress=60, error_message='Timed out')
        response = self.client.get(f'/research/{JOB_ID}/')
        self.assertContains(response, 'Timed out')
        states = [step['state'] for step in response.context['steps']]
        self.assertEqual(states, ['done', 'done', 'stopped', 'upcoming', 'upcoming'])

    def test_completed_job_opens_on_report_and_renders_safely(self, client_class):
        client_class.return_value.get_job.return_value = job(status='COMPLETED', progress=100)
        client_class.return_value.get_report.return_value = {
            'title': 'Research report: heat pumps',
            'executive_summary': 'Two sources.',
            'content_markdown': (
                '# Title\n\n## Findings\n\n- Moves heat <script>x</script> [S1]\n\n'
                '## References\n\n[S1] [Energy guide](https://energy.gov/x)\n[S2] [Bad link](javascript:alert(1))'
            ),
            'sources': [
                {'label': 'S1', 'title': 'Energy guide', 'domain': 'energy.gov', 'url': 'https://energy.gov/x'},
                {'label': 'S2', 'title': 'Bad link', 'domain': 'evil', 'url': 'javascript:alert(1)'},
            ],
        }
        response = self.client.get(f'/research/{JOB_ID}/')
        self.assertEqual(response.context['tab'], 'report')
        self.assertContains(response, '<h2 id="findings">Findings</h2>', html=False)
        self.assertContains(response, 'href="#findings"')
        self.assertContains(response, 'href="?tab=sources#S1"')
        self.assertContains(response, '&lt;script&gt;')
        self.assertNotContains(response, '<script>x</script>')
        self.assertContains(response, 'href="https://energy.gov/x"')
        self.assertNotContains(response, 'href="javascript:')

        response = self.client.get(f'/research/{JOB_ID}/?tab=sources')
        self.assertContains(response, 'id="S1"')
        self.assertContains(response, 'href="https://energy.gov/x"')
        self.assertNotContains(response, 'href="javascript:')

    def test_missing_job_is_404(self, client_class):
        client_class.return_value.get_job.side_effect = ResearchServiceError('Not found.', status_code=404)
        response = self.client.get(f'/research/{JOB_ID}/')
        self.assertEqual(response.status_code, 404)

    def test_progress_json(self, client_class):
        client_class.return_value.get_progress.return_value = {
            'status': 'COMPLETED', 'progress': 100, 'error_message': '',
        }
        response = self.client.get(f'/research/{JOB_ID}/progress/')
        self.assertEqual(response.json()['is_active'], False)

    def test_cancel_requires_post(self, client_class):
        response = self.client.get(f'/research/{JOB_ID}/cancel/')
        self.assertEqual(response.status_code, 405)
        client_class.return_value.cancel_job.assert_not_called()

    def test_cancel(self, client_class):
        client_class.return_value.cancel_job.return_value = job(status='CANCELLED')
        response = self.client.post(f'/research/{JOB_ID}/cancel/')
        self.assertRedirects(response, f'/research/{JOB_ID}/', fetch_redirect_response=False)
        client_class.return_value.cancel_job.assert_called_once_with(JOB_ID)


@override_settings(RESEARCH_SERVICE_URL='http://research.test')
class ResearchClientTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('researcher', 'r@example.com', 'strong-password')

    def _mock_http(self, http_class, status_code=200, body=None):
        response = MagicMock()
        response.status_code = status_code
        response.is_error = status_code >= 400
        response.content = b'x'
        response.json.return_value = body
        http_class.return_value.__enter__.return_value.request.return_value = response
        return http_class.return_value.__enter__.return_value.request

    @patch('web.research_client.httpx.Client')
    def test_sends_jwt_for_the_signed_in_user(self, http_class):
        request = self._mock_http(http_class, body=[])
        ResearchClient(self.user).list_jobs()
        method, url = request.call_args.args
        self.assertEqual((method, url), ('GET', 'http://research.test/api/research/'))
        token = request.call_args.kwargs['headers']['Authorization'].split(' ', 1)[1]
        self.assertEqual(str(AccessToken(token)['user_id']), str(self.user.id))

    @patch('web.research_client.httpx.Client')
    def test_error_body_becomes_message(self, http_class):
        self._mock_http(http_class, status_code=400, body={'depth': ['Depth must be quick, standard, or deep.']})
        with self.assertRaises(ResearchServiceError) as ctx:
            ResearchClient(self.user).create_job('Q', 'bad')
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn('Depth must be', str(ctx.exception))


class RenderMarkdownTests(SimpleTestCase):
    def test_structure(self):
        output = render_markdown('# Title\n\n## Part\n\nText **bold**.\n\n- one [S1]\n\n- two', skip_title=True)
        self.assertNotIn('Title', output)
        self.assertIn('<h2 id="part">Part</h2>', output)
        self.assertIn('<strong>bold</strong>', output)
        self.assertEqual(output.count('<ul>'), 1)
        toc = []
        render_markdown('## Part one\n\n## Part one', toc=toc)
        self.assertEqual(toc, [('part-one', 'Part one'), ('part-one-2', 'Part one')])

    def test_reference_lines_become_a_list(self):
        output = render_markdown('[S1] [A](https://a.com) — a.com\n[S2] [B](https://b.com) — b.com')
        self.assertIn('<ul class="references">', output)
        self.assertEqual(output.count('<li>'), 2)
        self.assertIn('<span class="cite">S1</span>', output)

    def test_escapes_html_and_unsafe_links(self):
        output = render_markdown('<img src=x onerror=alert(1)> [x](javascript:alert(1)) [ok](https://a.b/?q=1&r=2)')
        self.assertNotIn('<img', output)
        self.assertNotIn('href="javascript', output)
        self.assertIn('href="https://a.b/?q=1&amp;r=2"', output)
