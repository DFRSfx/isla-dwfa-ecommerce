import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.factories import UserFactory


@pytest.mark.django_db
def test_logout_endpoint_blacklists_refresh_token():
    user = UserFactory()
    refresh = RefreshToken.for_user(user)

    client = APIClient()
    client.force_authenticate(user=user)

    # 1. Missing refresh token in payload returns 400
    res_bad = client.post("/api/v1/auth/logout/", {}, format="json")
    assert res_bad.status_code == 400

    # 2. Valid logout blacklists the token and returns 200
    res_ok = client.post(
        "/api/v1/auth/logout/",
        {"refresh": str(refresh)},
        format="json",
    )
    assert res_ok.status_code == 200
    assert "Sessão terminada" in res_ok.data["detail"]

    # 3. Trying to refresh with the blacklisted token fails with 401
    anon_client = APIClient()
    res_refresh = anon_client.post(
        "/api/v1/auth/token/refresh/",
        {"refresh": str(refresh)},
        format="json",
    )
    assert res_refresh.status_code == 401
