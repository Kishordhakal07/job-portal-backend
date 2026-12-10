import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_frontend_origin_is_allowed_with_credentials(api_client):
    response = api_client.get(reverse('job-public-list'), HTTP_ORIGIN='http://localhost:3000')
    assert response['Access-Control-Allow-Origin'] == 'http://localhost:3000'
    assert response['Access-Control-Allow-Credentials'] == 'true'


def test_unknown_origin_gets_no_cors_headers(api_client):
    response = api_client.get(reverse('job-public-list'), HTTP_ORIGIN='http://evil.example.com')
    assert 'Access-Control-Allow-Origin' not in response