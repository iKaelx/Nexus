from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_and_me(self):
        response = self.client.post('/api/auth/register/', {
            'username': 'researcher',
            'email': 'researcher@example.com',
            'password': 'strong-password',
        })
        self.assertEqual(response.status_code, 201)

        login = self.client.post('/api/auth/login/', {
            'username': 'researcher',
            'password': 'strong-password',
        })
        self.assertEqual(login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        me = self.client.get('/api/auth/me/')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data['username'], 'researcher')

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user('researcher', 'first@example.com', 'password')
        response = self.client.post('/api/auth/register/', {
            'username': 'researcher',
            'email': 'second@example.com',
            'password': 'strong-password',
        })
        self.assertEqual(response.status_code, 400)
