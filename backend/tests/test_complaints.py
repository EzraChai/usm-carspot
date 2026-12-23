import os
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine, select
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password, sessions
from app.database import get_db
from app.main import app
from app.models import (
    AdminBase,
    Base,
    Bay,
    BayType,
    LocationRecord,
    User,
    Violation,
    Zone,
)

TEST_ADMIN_EMAIL = "test-admin@example.com"
TEST_ADMIN_PASSWORD = "test-password-for-auth-tests"


@compiles(BigInteger, "sqlite")
def compile_big_integer_for_sqlite(_type, _compiler, **_kwargs):
    return "INTEGER"


class ComplaintApiTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "ADMIN_SESSION_COOKIE_SECURE": "false",
            },
        )
        self.environment.start()
        sessions.clear()
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        AdminBase.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        now = datetime.now(timezone.utc)

        with self.Session.begin() as session:
            session.add(
                LocationRecord(
                    id=1,
                    name="Indah Kembara",
                    video_path="parking.mp4",
                    map_name="parking.json",
                )
            )
            session.add(
                Zone(
                    id=1,
                    name="Indah Kembara",
                    is_active=True,
                    created_at=now,
                )
            )
            session.add(BayType(id=1, name="General"))
            session.add(
                User(
                    id=2,
                    full_name="Test Admin",
                    email=TEST_ADMIN_EMAIL,
                    password_hash=hash_password(TEST_ADMIN_PASSWORD),
                    role="admin",
                    is_active=True,
                    created_at=now,
                )
            )
            session.add(
                Bay(
                    id=1,
                    zone_id=1,
                    bay_type_id=1,
                    bay_code="A01",
                    current_status="free",
                    is_active=True,
                    created_at=now,
                )
            )

        def override_get_db():
            with self.Session() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        sessions.clear()
        self.environment.stop()
        self.engine.dispose()

    def test_complaint_saves_plate_type_bay_and_image(self):
        image = b"\x89PNG\r\n\x1a\ncomplaint-photo"
        response = self.client.post(
            "/violations/complaints",
            data={
                "location_id": "1",
                "bay_code": "a01",
                "license_plate": "paa 1234",
                "violation_type": "double_parking",
            },
            files={"evidence": ("car.png", image, "image/png")},
        )

        self.assertEqual(response.status_code, 201, response.text)
        complaint = response.json()
        self.assertEqual(complaint["bay_code"], "A01")
        self.assertEqual(complaint["license_plate"], "PAA 1234")
        self.assertEqual(complaint["review_status"], "pending")

        with self.Session() as session:
            saved = session.scalar(select(Violation).where(Violation.id == complaint["id"]))
            self.assertEqual(saved.violation_type, "double_parking")
            self.assertEqual(saved.evidence_image, image)

        login = self.client.post(
            "/auth/login",
            json={
                "email": TEST_ADMIN_EMAIL,
                "password": TEST_ADMIN_PASSWORD,
            },
        )
        self.assertEqual(login.status_code, 200)

        listing = self.client.get("/violations/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()[0]["license_plate"], "PAA 1234")
        evidence = self.client.get(complaint["evidence_image_url"])
        self.assertEqual(evidence.status_code, 200)
        self.assertEqual(evidence.content, image)
        self.assertEqual(evidence.headers["content-type"], "image/png")

    def test_rejects_invalid_image_and_bay(self):
        fields = {
            "location_id": "1",
            "bay_code": "A01",
            "license_plate": "PAA1234",
            "violation_type": "overtime",
        }
        invalid_image = self.client.post(
            "/violations/complaints",
            data=fields,
            files={"evidence": ("car.jpg", b"not an image", "image/jpeg")},
        )
        self.assertEqual(invalid_image.status_code, 415)

        unknown_bay = self.client.post(
            "/violations/complaints",
            data={**fields, "bay_code": "Z99"},
            files={
                "evidence": (
                    "car.png",
                    b"\x89PNG\r\n\x1a\nphoto",
                    "image/png",
                )
            },
        )
        self.assertEqual(unknown_bay.status_code, 404)

    def test_accepts_incorrect_occupancy_status(self):
        response = self.client.post(
            "/violations/complaints",
            data={
                "location_id": "1",
                "bay_code": "A01",
                "license_plate": "PAA1234",
                "violation_type": "incorrect_occupancy_status",
            },
            files={
                "evidence": (
                    "car.png",
                    b"\x89PNG\r\n\x1a\nphoto",
                    "image/png",
                )
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(
            response.json()["violation_type"],
            "incorrect_occupancy_status",
        )


if __name__ == "__main__":
    unittest.main()
