import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.services import get_face_service, get_storage


def main() -> None:
    if os.environ.get("CLOUD_INIT_ENABLED", "0") != "1":
        print("cloud init disabled, skip")
        return

    app = create_app()
    with app.app_context():
        if not app.config.get("HUAWEICLOUD_AK") or not app.config.get("HUAWEICLOUD_SK"):
            print("cloud init skipped: AK/SK not configured")
            return
        get_storage().ensure_bucket()
        get_face_service().ensure_face_set()
        print("cloud resources ready")


if __name__ == "__main__":
    main()
