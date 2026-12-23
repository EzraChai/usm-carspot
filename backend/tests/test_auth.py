import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password, sessions
from app.database import get_db
from app.main import app
from app.models import AdminBase, User

TEST_ADMIN_EMAIL = "test-admin@example.com"
TEST_ADMIN_PASSWORD = "test-password-for-auth-tests"


class AdminAuthApiTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "ADMIN_USERNAME": "ignored-env-admin",
                "ADMIN_PASSWORD": "ignored-env-password",
                "ADMIN_SESSION_COOKIE_SECURE": "false",
                "ADMIN_ALLOWED_ORIGINS": "http://localhost:5173",
            },
        )
        self.environment.start()
        sessions.clear()
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        AdminBase.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

        with self.Session.begin() as session:
            session.add(
                User(
                    id=1,
                    full_name="Test Admin",
                    email=TEST_ADMIN_EMAIL,
                    password_hash=hash_password(TEST_ADMIN_PASSWORD),
                    role="admin",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                )
            )

        def override_get_db():
            with self.Session() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(
            app,
            headers={"Origin": "http://localhost:5173"},
        )

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.pop(get_db, None)
        self.engine.dispose()
        sessions.clear()
        self.environment.stop()

    def test_admin_api_requires_login(self):
        response = self.client.get("/analytics/overview")

        self.assertEqual(response.status_code, 401)

    def test_admin_api_rejects_other_frontend_origins(self):
        response = self.client.get(
            "/analytics/overview",
            headers={"Origin": "http://localhost:5174"},
        )

        self.assertEqual(response.status_code, 403)

    def test_login_session_and_logout(self):
        rejected = self.client.post(
            "/auth/login",
            json={
                "email": TEST_ADMIN_EMAIL,
                "password": "incorrect",
            },
        )
        self.assertEqual(rejected.status_code, 401)
        self.assertNotIn("carspot_admin_session", self.client.cookies)

        response = self.client.post(
            "/auth/login",
            json={
                "email": TEST_ADMIN_EMAIL.upper(),
                "password": TEST_ADMIN_PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["authenticated"])
        self.assertIn("httponly", response.headers["set-cookie"].lower())

        protected = self.client.get("/analytics/overview")
        self.assertEqual(protected.status_code, 200)

        current_session = self.client.get("/auth/session")
        self.assertEqual(current_session.json()["email"], TEST_ADMIN_EMAIL)

        logout = self.client.post("/auth/logout")
        self.assertEqual(logout.status_code, 204)
        self.assertFalse(self.client.get("/auth/session").json()["authenticated"])
        self.assertEqual(
            self.client.get("/analytics/overview").status_code,
            401,
        )

    def test_secure_cookie_uses_host_prefix(self):
        with patch.dict(os.environ, {"ADMIN_SESSION_COOKIE_SECURE": "true"}):
            response = self.client.post(
                "/auth/login",
                json={
                    "email": TEST_ADMIN_EMAIL,
                    "password": TEST_ADMIN_PASSWORD,
                },
            )

        self.assertEqual(response.status_code, 200)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("__host-carspot_admin_session=", cookie)
        self.assertIn("; secure", cookie)
        self.assertIn("; path=/", cookie)
        self.assertNotIn("domain=", cookie)

    def test_non_admin_database_user_cannot_sign_in(self):
        with self.Session.begin() as session:
            session.add(
                User(
                    id=2,
                    full_name="Regular User",
                    email="user@example.com",
                    password_hash=hash_password(TEST_ADMIN_PASSWORD),
                    role="user",
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                )
            )

        response = self.client.post(
            "/auth/login",
            json={
                "email": "user@example.com",
                "password": TEST_ADMIN_PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 401)

    def test_inactive_admin_cannot_sign_in(self):
        with self.Session.begin() as session:
            session.add(
                User(
                    id=3,
                    full_name="Inactive Admin",
                    email="inactive-admin@example.com",
                    password_hash=hash_password(TEST_ADMIN_PASSWORD),
                    role="admin",
                    is_active=False,
                    created_at=datetime.now(timezone.utc),
                )
            )

        response = self.client.post(
            "/auth/login",
            json={
                "email": "inactive-admin@example.com",
                "password": TEST_ADMIN_PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
