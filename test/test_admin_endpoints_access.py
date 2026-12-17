"""
Access control for /api/v1/admin endpoints.

Creating invitations and assigning owners grants control over a business,
so both endpoints must be restricted to platform admins.
These tests need no database or network: the DB session and the
authenticated user are replaced through FastAPI dependency overrides.
"""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies.auth import require_webapp_auth
from app.api.endpoints import admin
from app.database import get_database

INVITE_URL = "/api/v1/admin/create-invite"
ASSIGN_URL = "/api/v1/admin/assign-owner"
INVITE_BODY = {"business_id": 1, "role": "OWNER"}
ASSIGN_BODY = {"user_email": "someone@example.com", "business_id": 1}


def _user(is_platform_admin: bool) -> MagicMock:
    user = MagicMock()
    user.id = 42
    user.email = "user@example.com"
    user.is_platform_admin.return_value = is_platform_admin
    return user


@pytest.fixture
def app() -> FastAPI:
    application = FastAPI()
    application.include_router(admin.router, prefix="/api/v1")
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = SimpleNamespace(id=1, name="Demo Salon")
    application.dependency_overrides[get_database] = lambda: db
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _login_as(app: FastAPI, user: MagicMock) -> None:
    app.dependency_overrides[require_webapp_auth] = lambda: user


@pytest.mark.parametrize("url,body", [(INVITE_URL, INVITE_BODY), (ASSIGN_URL, ASSIGN_BODY)])
def test_anonymous_request_is_rejected(client, url, body):
    with patch.object(admin.InvitationService, "create_invitation") as create_invitation:
        response = client.post(url, json=body)

    assert response.status_code == 401
    create_invitation.assert_not_called()


@pytest.mark.parametrize("url,body", [(INVITE_URL, INVITE_BODY), (ASSIGN_URL, ASSIGN_BODY)])
def test_business_user_without_platform_role_is_forbidden(app, client, url, body):
    _login_as(app, _user(is_platform_admin=False))

    with patch.object(admin.InvitationService, "create_invitation") as create_invitation, \
         patch.object(admin.BusinessUserService, "assign_user_to_business") as assign:
        response = client.post(url, json=body)

    assert response.status_code == 403
    create_invitation.assert_not_called()
    assign.assert_not_called()


def test_platform_admin_can_create_invitation(app, client):
    _login_as(app, _user(is_platform_admin=True))
    invitation = MagicMock(token="tok")
    invitation.expires_at.isoformat.return_value = "2030-01-01T00:00:00+00:00"

    with patch.object(admin.InvitationService, "create_invitation", return_value=invitation), \
         patch.object(admin.InvitationService, "generate_invitation_link", return_value="https://x/invite?token=tok"):
        response = client.post(INVITE_URL, json=INVITE_BODY)

    assert response.status_code == 200
    assert response.json()["invitation_link"] == "https://x/invite?token=tok"
