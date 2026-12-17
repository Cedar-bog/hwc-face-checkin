import uuid
from datetime import datetime, timezone

from .extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _bigint_pk():
    return db.BigInteger().with_variant(db.Integer, "sqlite")


class Admin(db.Model):
    __tablename__ = "admin"

    id = db.Column(_bigint_pk(), primary_key=True, autoincrement=True)
    username = db.Column(db.String(32), nullable=False, unique=True)
    password_hash = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Person(db.Model):
    __tablename__ = "person"

    id = db.Column(_bigint_pk(), primary_key=True, autoincrement=True)
    name = db.Column(db.String(32), nullable=False)
    student_no = db.Column(db.String(32), nullable=False, unique=True)
    dept = db.Column(db.String(64), nullable=True)
    face_uuid = db.Column(db.String(36), nullable=False, unique=True, default=lambda: str(uuid.uuid4()))
    face_id = db.Column(db.String(64), nullable=False)
    image_key = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    checkins = db.relationship(
        "Checkin",
        backref="person",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    account = db.relationship(
        "ParticipantAccount", back_populates="person", uselist=False,
        cascade="all, delete-orphan",
    )


class ParticipantAccount(db.Model):
    __tablename__ = "participant_account"

    person_id = db.Column(
        _bigint_pk(), db.ForeignKey("person.id", ondelete="CASCADE"),
        primary_key=True, autoincrement=False,
    )
    password_hash = db.Column(db.String(100), nullable=False)
    person = db.relationship("Person", back_populates="account")


class Checkin(db.Model):
    __tablename__ = "checkin"
    __table_args__ = (
        db.Index("idx_person_time", "person_id", "created_at"),
        db.Index("idx_time", "created_at"),
    )

    id = db.Column(_bigint_pk(), primary_key=True, autoincrement=True)
    person_id = db.Column(
        _bigint_pk(),
        db.ForeignKey("person.id", ondelete="CASCADE"),
        nullable=False,
    )
    similarity = db.Column(db.Numeric(4, 3), nullable=False)
    image_key = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
