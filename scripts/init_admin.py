import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import bcrypt
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.models import Admin


def main() -> None:
    username = os.environ.get("ADMIN_USERNAME", "admin")
    password = os.environ.get("ADMIN_PASSWORD", "")

    if not password:
        raise SystemExit("ADMIN_PASSWORD is required")
    if len(password.encode("utf-8")) > 72:
        raise SystemExit("ADMIN_PASSWORD must be at most 72 bytes")

    app = create_app()
    with app.app_context():
        existing = db.session.execute(
            select(Admin).where(Admin.username == username)
        ).scalar_one_or_none()
        if existing is not None:
            print(f"admin {username} already exists")
            return

        password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        db.session.add(
            Admin(
                username=username,
                password_hash=password_hash,
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        db.session.commit()
        print(f"admin {username} created")


if __name__ == "__main__":
    main()
