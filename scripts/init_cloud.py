import os

from app import create_app
from app.services import get_face_service, get_storage


def main() -> None:
    if os.environ.get("CLOUD_INIT_ENABLED", "0") != "1":
        print("cloud init disabled, skip")
        return

    app = create_app()
    with app.app_context():
        get_storage().ensure_bucket()
        get_face_service().ensure_face_set()
        print("cloud resources ready")


if __name__ == "__main__":
    main()
