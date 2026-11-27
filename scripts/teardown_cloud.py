import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.services import get_face_service, get_storage


def main() -> None:
    app = create_app()
    with app.app_context():
        if not app.config.get("HUAWEICLOUD_AK") or not app.config.get("OBS_BUCKET"):
            print("cloud teardown skipped: credentials not configured")
            return

        errors: list[str] = []

        storage = get_storage()
        try:
            keys = storage.list_keys("")
            for key in keys:
                storage.delete(key)
            storage.delete_bucket()
            print(f"OBS bucket {app.config['OBS_BUCKET']} deleted")
        except Exception as exc:
            errors.append(f"OBS: {exc}")

        try:
            get_face_service().delete_face_set()
            print(f"FRS face set {app.config['FRS_FACE_SET_NAME']} deleted")
        except Exception as exc:
            errors.append(f"FRS: {exc}")

        for error in errors:
            print(f"cleanup error: {error}")
        if errors:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
