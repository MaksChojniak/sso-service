import base64
import hashlib
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from models.clients import ClientApplication
from models.tokens import AccessToken, AuthorizationCode, RefreshToken
from services.crypto import (
    generate_client_secret, generate_rsa_keypair, generate_self_signed_cert,
    generate_token, hash_client_secret, hash_token, private_key_to_pem,
)


User = get_user_model()


class OIDCFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='alice@example.com',
            username='alice',
            password='Password123!',
            first_name='Alice',
            last_name='Smith',
        )
        self.plain_secret = generate_client_secret()
        self.key = generate_rsa_keypair()
        self.client_app = ClientApplication.objects.create(
            name='Test App',
            service_url='https://app.example.com',
            redirect_uris=['https://app.example.com/callback'],
            client_secret_hash=hash_client_secret(self.plain_secret),
            signing_key_pem=private_key_to_pem(self.key),
            signing_cert_pem=generate_self_signed_cert(self.key, 'Test App'),
        )

    def create_auth_code(self, **fields):
        """Store an authorization code for the test client; return its plain value."""
        code = generate_token()
        AuthorizationCode.objects.create(
            code_hash=hash_token(code),
            client=self.client_app,
            user=self.user,
            redirect_uri='https://app.example.com/callback',
            **fields,
        )
        return code

    def create_access_token(self, **fields):
        """Store an access token for the test client and user; return its plain value."""
        token = generate_token()
        AccessToken.objects.create(
            token_hash=hash_token(token), client=self.client_app, user=self.user, **fields,
        )
        return token

    def test_discovery_and_jwks(self):
        disc_res = self.client.get(reverse('oidc-discovery'))
        self.assertEqual(disc_res.status_code, 200)
        self.assertIn('authorization_endpoint', disc_res.json())

        jwks_res = self.client.get(reverse('oidc-jwks'))
        self.assertEqual(jwks_res.status_code, 200)
        keys = jwks_res.json().get('keys', [])
        self.assertGreaterEqual(len(keys), 1)
        self.assertEqual(keys[0]['kid'], str(self.client_app.client_id))

    def test_full_oidc_authorization_code_flow_with_pkce(self):
        # 1. Prepare PKCE
        verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
        digest = hashlib.sha256(verifier.encode('ascii')).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')

        # 2. Authorize while logged in
        self.client.force_login(self.user)
        auth_url = reverse('oidc-authorize')
        response = self.client.get(auth_url, {
            'client_id': str(self.client_app.client_id),
            'redirect_uri': 'https://app.example.com/callback',
            'response_type': 'code',
            'scope': 'openid profile email',
            'state': 'xyz123',
            'code_challenge': challenge,
            'code_challenge_method': 'S256',
        })

        self.assertEqual(response.status_code, 302)
        parsed = urlparse(response.url)
        params = parse_qs(parsed.query)
        self.assertIn('code', params)
        self.assertEqual(params['state'][0], 'xyz123')
        code = params['code'][0]

        # 3. Exchange code at /oidc/token
        token_url = reverse('oidc-token')
        token_res = self.client.post(token_url, {
            'grant_type': 'authorization_code',
            'client_id': str(self.client_app.client_id),
            'client_secret': self.plain_secret,
            'code': code,
            'redirect_uri': 'https://app.example.com/callback',
            'code_verifier': verifier,
        })
        self.assertEqual(token_res.status_code, 200)
        tokens = token_res.json()
        self.assertIn('access_token', tokens)
        self.assertIn('id_token', tokens)
        self.assertIn('refresh_token', tokens)

        # Only hashes are stored, never the codes and tokens handed to the client
        self.assertTrue(AuthorizationCode.objects.filter(code_hash=hash_token(code)).exists())
        self.assertTrue(AccessToken.objects.filter(token_hash=hash_token(tokens['access_token'])).exists())
        self.assertTrue(RefreshToken.objects.filter(token_hash=hash_token(tokens['refresh_token'])).exists())
        stored_values = [
            *AuthorizationCode.objects.values_list('code_hash', flat=True),
            *AccessToken.objects.values_list('token_hash', flat=True),
            *RefreshToken.objects.values_list('token_hash', flat=True),
        ]
        for plain in (code, tokens['access_token'], tokens['refresh_token']):
            self.assertNotIn(plain, stored_values)

        # 4. Access /oidc/userinfo with AccessToken
        userinfo_url = reverse('oidc-userinfo')
        uinfo_res = self.client.get(
            userinfo_url,
            HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}"
        )
        self.assertEqual(uinfo_res.status_code, 200)
        claims = uinfo_res.json()
        self.assertEqual(claims['email'], 'alice@example.com')
        self.assertEqual(claims['name'], 'Alice Smith')

    def test_unauthenticated_authorize_redirects_to_login(self):
        auth_url = reverse('oidc-authorize')
        response = self.client.get(auth_url, {
            'client_id': str(self.client_app.client_id),
            'redirect_uri': 'https://app.example.com/callback',
            'response_type': 'code',
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith('/login'))

    def test_authorize_via_post_uses_posted_scope(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('oidc-authorize'), {
            'client_id': str(self.client_app.client_id),
            'redirect_uri': 'https://app.example.com/callback',
            'response_type': 'code',
            'scope': 'openid email',
        })
        self.assertEqual(response.status_code, 302)
        code = parse_qs(urlparse(response.url).query)['code'][0]
        self.assertEqual(AuthorizationCode.objects.get(code_hash=hash_token(code)).scope, 'openid email')

    def test_unauthenticated_authorize_via_post_keeps_parameters_in_next(self):
        response = self.client.post(reverse('oidc-authorize'), {
            'client_id': str(self.client_app.client_id),
            'redirect_uri': 'https://app.example.com/callback',
            'response_type': 'code',
        })
        self.assertEqual(response.status_code, 302)
        next_url = parse_qs(urlparse(response.url).query)['next'][0]
        self.assertIn(f'client_id={self.client_app.client_id}', next_url)

    def test_malformed_client_id_is_rejected_without_server_error(self):
        authorize_res = self.client.get(reverse('oidc-authorize'), {
            'client_id': 'not-a-uuid',
            'redirect_uri': 'https://app.example.com/callback',
            'response_type': 'code',
        })
        self.assertEqual(authorize_res.status_code, 400)

        token_res = self.client.post(reverse('oidc-token'), {
            'grant_type': 'authorization_code',
            'client_id': 'not-a-uuid',
            'client_secret': 'whatever',
        })
        self.assertEqual(token_res.status_code, 401)

        jwks_res = self.client.get(reverse('oidc-jwks'), {'client_id': 'not-a-uuid'})
        self.assertEqual(jwks_res.status_code, 200)
        self.assertEqual(jwks_res.json()['keys'], [])

    def test_token_accepts_form_urlencoded_basic_credentials(self):
        self.client.force_login(self.user)
        code = self.create_auth_code()
        credentials = f'{self.client_app.client_id}:{self.plain_secret}'.replace('-', '%2D')
        basic = base64.b64encode(credentials.encode()).decode()
        response = self.client.post(reverse('oidc-token'), {
            'grant_type': 'authorization_code',
            'code': code,
            'redirect_uri': 'https://app.example.com/callback',
        }, HTTP_AUTHORIZATION=f'Basic {basic}')
        self.assertEqual(response.status_code, 200)

    def test_userinfo_accepts_post(self):
        access_token = self.create_access_token(scope='openid email')
        response = self.client.post(
            reverse('oidc-userinfo'),
            HTTP_AUTHORIZATION=f'Bearer {access_token}',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['email'], 'alice@example.com')

    def test_oauth_errors_use_protocol_codes_and_statuses(self):
        token_url = reverse('oidc-token')
        credentials = {
            'client_id': str(self.client_app.client_id),
            'client_secret': self.plain_secret,
        }

        bad_secret = self.client.post(token_url, {**credentials, 'client_secret': 'wrong', 'grant_type': 'authorization_code'})
        self.assertEqual(bad_secret.status_code, 401)
        self.assertEqual(bad_secret.json()['error'], 'invalid_client')

        missing_code = self.client.post(token_url, {**credentials, 'grant_type': 'authorization_code'})
        self.assertEqual(missing_code.status_code, 400)
        self.assertEqual(missing_code.json()['error'], 'invalid_request')

        bad_code = self.client.post(token_url, {**credentials, 'grant_type': 'authorization_code', 'code': 'nope'})
        self.assertEqual(bad_code.status_code, 400)
        self.assertEqual(bad_code.json()['error'], 'invalid_grant')

        bad_grant = self.client.post(token_url, {**credentials, 'grant_type': 'password'})
        self.assertEqual(bad_grant.status_code, 400)
        self.assertEqual(bad_grant.json(), {'error': 'unsupported_grant_type'})

        bad_token = self.client.get(reverse('oidc-userinfo'), HTTP_AUTHORIZATION='Bearer nope')
        self.assertEqual(bad_token.status_code, 401)
        self.assertEqual(bad_token.json()['error'], 'invalid_token')

    def test_userinfo_rejects_tokens_of_deactivated_client(self):
        access_token = self.create_access_token(scope='openid email')
        self.client_app.is_active = False
        self.client_app.save(update_fields=['is_active'])

        response = self.client.get(
            reverse('oidc-userinfo'),
            HTTP_AUTHORIZATION=f'Bearer {access_token}',
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['error'], 'invalid_token')

    def test_code_of_deactivated_user_cannot_be_exchanged(self):
        code = self.create_auth_code()
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])

        response = self.client.post(reverse('oidc-token'), {
            'grant_type': 'authorization_code',
            'client_id': str(self.client_app.client_id),
            'client_secret': self.plain_secret,
            'code': code,
            'redirect_uri': 'https://app.example.com/callback',
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'invalid_grant')
        self.assertFalse(AccessToken.objects.exists())

    def test_refresh_token_grant_issues_new_access_token(self):
        refresh_token = generate_token()
        RefreshToken.objects.create(
            token_hash=hash_token(refresh_token), client=self.client_app, user=self.user, scope='openid email',
        )
        response = self.client.post(reverse('oidc-token'), {
            'grant_type': 'refresh_token',
            'client_id': str(self.client_app.client_id),
            'client_secret': self.plain_secret,
            'refresh_token': refresh_token,
        })
        self.assertEqual(response.status_code, 200)
        access_token = response.json()['access_token']
        self.assertTrue(AccessToken.objects.filter(token_hash=hash_token(access_token)).exists())

        userinfo = self.client.get(reverse('oidc-userinfo'), HTTP_AUTHORIZATION=f'Bearer {access_token}')
        self.assertEqual(userinfo.json()['email'], 'alice@example.com')

        hash_as_token = self.client.post(reverse('oidc-token'), {
            'grant_type': 'refresh_token',
            'client_id': str(self.client_app.client_id),
            'client_secret': self.plain_secret,
            'refresh_token': hash_token(refresh_token),
        })
        self.assertEqual(hash_as_token.status_code, 400)
