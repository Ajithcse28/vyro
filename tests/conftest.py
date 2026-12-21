"""Shared pytest fixtures for VYRO full-stack testing."""

import os
import re
import tempfile

import pytest

from app import create_app
from app.cli import seed_initial_catalog
from app.extensions import db
from app.models import User


@pytest.fixture()
def app():
    """Create an isolated Flask app instance with temporary DB and upload folder."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "vyro_test.sqlite")
        upload_dir = os.path.join(tmp_dir, "uploads")
        os.makedirs(upload_dir, exist_ok=True)

        os.environ["TEST_DATABASE_URL"] = f"sqlite:///{db_path}"
        application = create_app("testing")
        application.config.update(
            SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
            UPLOAD_FOLDER=upload_dir,
            SERVER_NAME="localhost",
            SECRET_KEY="test-secret-key-not-for-prod",
        )

        with application.app_context():
            db.create_all()
            seed_initial_catalog()

            admin1 = User(
                username="jeevanandhan",
                display_name="Jeevanandhan S",
                email="itsmejeevs2418@gmail.com",
                role="admin",
                is_active_account=True,
            )
            admin1.set_password("JeevsStrongPass#2026")

            admin2 = User(
                username="haridharan",
                display_name="Haridharan",
                email="haridharan@vyro.local",
                role="admin",
                is_active_account=True,
            )
            admin2.set_password("HariStrongPass#2026")

            db.session.add_all([admin1, admin2])
            db.session.commit()

            yield application

            db.session.remove()
            db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client."""
    return app.test_client()


def extract_csrf_token(html_bytes: bytes) -> str:
    """Extract CSRF token from rendered HTML form."""
    text = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', text)
    assert match, "CSRF token not found in form response."
    return match.group(1)


def login_admin(client, username: str = "jeevanandhan", password: str = "JeevsStrongPass#2026"):
    """Helper to sign into the VYRO admin dashboard with valid CSRF token."""
    resp = client.get("/admin/login")
    token = extract_csrf_token(resp.data)
    return client.post(
        "/admin/login",
        data={
            "csrf_token": token,
            "username": username,
            "password": password,
        },
        follow_redirects=True,
    )
