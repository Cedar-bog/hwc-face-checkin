from sqlalchemy import text

from app import create_app
from app.extensions import db


def main() -> None:
    app = create_app()
    with app.app_context():
        db.session.execute(text("SELECT 1"))
        print("selfcheck: database ok")


if __name__ == "__main__":
    main()
