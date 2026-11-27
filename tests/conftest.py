import bcrypt
import pytest

from app import create_app
from app.extensions import db
from app.models import Admin
from app.ratelimit import login_limiter
from app.services.fake import FakeFaceService, FakeStorage


@pytest.fixture(autouse=True)
def reset_login_limiter():
    login_limiter.clear()
    yield
    login_limiter.clear()


@pytest.fixture()
def fake_face():
    return FakeFaceService()


@pytest.fixture()
def fake_storage():
    return FakeStorage()


@pytest.fixture()
def app(fake_face, fake_storage):
    application = create_app(
        {
            "TESTING": True,
            "APP_ENV": "testing",
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "FACE_SERVICE": fake_face,
            "STORAGE": fake_storage,
            "FRS_MAX_CONCURRENCY": 1,
            "CHECKIN_IDEMPOTENCY_SECONDS": 60,
            "CHECKIN_RATE_LIMIT": 2,
            "CHECKIN_RATE_WINDOW": 60,
        }
    )
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin(app):
    with app.app_context():
        record = Admin(
            username="admin",
            password_hash=bcrypt.hashpw(
                b"secret", bcrypt.gensalt()
            ).decode("utf-8"),
        )
        db.session.add(record)
        db.session.commit()
        return {"id": record.id, "username": record.username}
