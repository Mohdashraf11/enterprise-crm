import uuid

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

User = get_user_model()


@pytest.mark.django_db
def test_me_requires_authentication(api_client):
    url = reverse("accounts:me")
    res = api_client.get(url)
    assert res.status_code in (401, 403)


@pytest.mark.django_db
def test_register_login_and_me_flow(api_client):
    email = f"auth_{uuid.uuid4().hex[:8]}@example.com"
    password = "StrongPassword123!"

    reg_res = api_client.post(
        reverse("accounts:register"),
        data={"email": email, "password": password, "full_name": "Test User"},
        format="json",
    )
    assert reg_res.status_code in (200, 201)

    login_res = api_client.post(
        reverse("accounts:login"),
        data={"email": email, "password": password},
        format="json",
    )
    assert login_res.status_code == 200
    access = login_res.data["access"]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    me_res = api_client.get(reverse("accounts:me"))
    assert me_res.status_code == 200