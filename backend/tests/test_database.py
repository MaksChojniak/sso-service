import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from models.models import AccessToken, AuthorizationCode, ClientApplication, UserConsent

User = get_user_model()


class AdminDatabasePreviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='regular@example.com',
            password='password123',
            first_name='Regular',
            last_name='User',
        )
        self.admin = User.objects.create_superuser(
            email='admin@example.com',
            password='adminpassword123',
        )
        self.client_app = ClientApplication.objects.create(
            name='Portal',
            service_url='https://portal.example.com',
            redirect_uris=['https://portal.example.com/callback'],
            client_secret_hash='hashed-secret',
            signing_key_pem='private-key-pem',
            signing_cert_pem='cert-pem',
        )
        UserConsent.objects.create(
            client=self.client_app,
            user=self.user,
            granted_scopes='openid email',
        )

    def test_requires_authentication(self):
        response = self.client.get('/api/v1/admin/database/models')
        self.assertEqual(response.status_code, 401)

    def test_requires_staff_access(self):
        self.client.force_login(self.user)
        response = self.client.get('/api/v1/admin/database/models')
        self.assertEqual(response.status_code, 403)

        rows_response = self.client.get('/api/v1/admin/database/models/ssouser')
        self.assertEqual(rows_response.status_code, 403)

    def test_admin_can_list_all_core_models_automatically(self):
        self.client.force_login(self.admin)
        response = self.client.get('/api/v1/admin/database/models')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        keys = {m['key'] for m in data['models']}
        self.assertEqual(
            keys,
            {
                'ssouser',
                'clientapplication',
                'authorizationcode',
                'accesstoken',
                'refreshtoken',
                'userconsent',
            },
        )
        users_entry = next(m for m in data['models'] if m['key'] == 'ssouser')
        self.assertEqual(users_entry['count'], 2)

    def test_admin_can_fetch_model_rows_without_sensitive_fields(self):
        self.client.force_login(self.admin)

        users_res = self.client.get('/api/v1/admin/database/models/ssouser')
        self.assertEqual(users_res.status_code, 200)
        users_data = users_res.json()
        self.assertEqual(users_data['total_count'], 2)
        self.assertNotIn('password', users_data['rows'][0])

        clients_res = self.client.get('/api/v1/admin/database/models/clientapplication')
        self.assertEqual(clients_res.status_code, 200)
        clients_data = clients_res.json()
        self.assertEqual(clients_data['total_count'], 1)
        self.assertNotIn('client_secret_hash', clients_data['rows'][0])
        self.assertNotIn('signing_key_pem', clients_data['rows'][0])
        self.assertNotIn('signing_cert_pem', clients_data['rows'][0])

        consents_res = self.client.get('/api/v1/admin/database/models/userconsent')
        self.assertEqual(consents_res.status_code, 200)
        self.assertEqual(consents_res.json()['total_count'], 1)
        consent_data = consents_res.json()
        self.assertIn('form_fields', consent_data)
        self.assertIn('form_values', consent_data)
        consent_pk = str(consent_data['rows'][0]['id'])
        self.assertEqual(
            consent_data['form_values'][consent_pk]['client'],
            self.client_app.pk,
        )
        client_data = self.client.get(
            '/api/v1/admin/database/models/clientapplication',
        ).json()
        self.assertFalse(client_data['model']['create_allowed'])
        user_field_keys = [
            field['key']
            for field in self.client.get(
                '/api/v1/admin/database/models/ssouser',
            ).json()['form_fields']
        ]
        self.assertNotIn('password', user_field_keys)
        self.assertNotIn('is_staff', user_field_keys)
        self.assertNotIn('is_superuser', user_field_keys)
        self.assertNotIn('is_admin_user', user_field_keys)

    def test_admin_can_create_update_and_delete_model_rows(self):
        self.client.force_login(self.admin)
        new_user = User.objects.create_user(
            email='second@example.com',
            password='password123',
        )
        url = reverse('admin-database-model', args=['userconsent'])
        payload = {
            'client': self.client_app.pk,
            'user': new_user.pk,
            'granted_scopes': 'openid email',
        }

        created = self.client.post(
            url,
            data=json.dumps(payload),
            content_type='application/json',
        )
        self.assertEqual(created.status_code, 201)
        created_id = created.json()['created']['id']
        consent = UserConsent.objects.get(pk=created_id)
        self.assertEqual(consent.granted_scopes, 'openid email')

        updated = self.client.patch(
            reverse('admin-database-model-row', args=['userconsent', created_id]),
            data=json.dumps({'granted_scopes': 'openid'}),
            content_type='application/json',
        )
        self.assertEqual(updated.status_code, 200)
        consent.refresh_from_db()
        self.assertEqual(consent.granted_scopes, 'openid')

        deleted = self.client.delete(
            reverse('admin-database-model-row', args=['userconsent', created_id]),
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(UserConsent.objects.filter(pk=created_id).exists())

    def test_database_mutations_validate_input_and_protect_sensitive_fields(self):
        self.client.force_login(self.admin)

        rejected_create = self.client.post(
            reverse('admin-database-model', args=['clientapplication']),
            data=json.dumps({'name': 'Incomplete'}),
            content_type='application/json',
        )
        self.assertEqual(rejected_create.status_code, 400)

        rejected_update = self.client.patch(
            reverse('admin-database-model-row', args=['ssouser', self.user.pk]),
            data=json.dumps({'is_superuser': True}),
            content_type='application/json',
        )
        self.assertEqual(rejected_update.status_code, 400)

        invalid_relation = self.client.post(
            reverse('admin-database-model', args=['userconsent']),
            data=json.dumps({
                'client': 999999,
                'user': self.user.pk,
                'granted_scopes': 'openid',
            }),
            content_type='application/json',
        )
        self.assertEqual(invalid_relation.status_code, 400)

    def test_issued_credentials_cannot_be_rebound_or_created(self):
        auth_code = AuthorizationCode.objects.create(
            code_hash='0' * 64,
            client=self.client_app,
            user=self.admin,
            redirect_uri='https://portal.example.com/callback',
        )
        self.client.force_login(self.admin)

        for model_key in ('authorizationcode', 'accesstoken', 'refreshtoken'):
            data = self.client.get(f'/api/v1/admin/database/models/{model_key}').json()
            self.assertFalse(data['model']['create_allowed'])
            field_keys = {field['key'] for field in data['form_fields']}
            column_keys = {column['key'] for column in data['columns']}
            self.assertFalse({'code_hash', 'token_hash'} & column_keys)
            self.assertNotIn('user', field_keys)
            self.assertNotIn('client', field_keys)

        rebind = self.client.patch(
            reverse('admin-database-model-row', args=['authorizationcode', auth_code.pk]),
            data=json.dumps({'user': self.user.pk}),
            content_type='application/json',
        )
        self.assertEqual(rebind.status_code, 400)
        auth_code.refresh_from_db()
        self.assertEqual(auth_code.user, self.admin)

        create = self.client.post(
            reverse('admin-database-model', args=['accesstoken']),
            data=json.dumps({'client': self.client_app.pk, 'user': self.user.pk}),
            content_type='application/json',
        )
        self.assertEqual(create.status_code, 400)
        self.assertFalse(AccessToken.objects.exists())

        revoke = self.client.patch(
            reverse('admin-database-model-row', args=['authorizationcode', auth_code.pk]),
            data=json.dumps({'is_used': True}),
            content_type='application/json',
        )
        self.assertEqual(revoke.status_code, 200)
        auth_code.refresh_from_db()
        self.assertTrue(auth_code.is_used)

    def test_unknown_model_returns_404(self):
        self.client.force_login(self.admin)
        response = self.client.get('/api/v1/admin/database/models/non-existent')
        self.assertEqual(response.status_code, 404)
