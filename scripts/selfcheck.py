import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.extensions import db
from app.services import get_face_service, get_storage


def main() -> None:
    app = create_app()
    with app.app_context():
        db.session.execute(text("SELECT 1"))
        print("selfcheck: database ok")

        if app.config.get("HUAWEICLOUD_AK") and app.config.get("OBS_BUCKET"):
            get_storage().ensure_bucket()
            get_face_service().ensure_face_set()
            print("selfcheck: cloud ok")


if __name__ == "__main__":
    main()
