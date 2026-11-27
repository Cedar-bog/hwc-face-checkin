import os


def _as_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    APP_ENV = os.environ.get("APP_ENV", "production")
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///./dev.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }
    if not SQLALCHEMY_DATABASE_URI.startswith("sqlite"):
        SQLALCHEMY_ENGINE_OPTIONS.update({"pool_size": 5, "max_overflow": 5})

    MAX_CONTENT_LENGTH = 3 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool("SESSION_COOKIE_SECURE", False)
    PERMANENT_SESSION_LIFETIME = 8 * 3600

    TZ = os.environ.get("TZ", "Asia/Shanghai")

    HUAWEICLOUD_REGION = os.environ.get("HUAWEICLOUD_REGION", "cn-north-4")
    HUAWEICLOUD_AK = os.environ.get("HUAWEICLOUD_AK", "")
    HUAWEICLOUD_SK = os.environ.get("HUAWEICLOUD_SK", "")
    HUAWEICLOUD_PROJECT_ID = os.environ.get("HUAWEICLOUD_PROJECT_ID", "")

    FRS_ENDPOINT = os.environ.get(
        "FRS_ENDPOINT", "face.cn-north-4.myhuaweicloud.com"
    )
    FRS_FACE_SET_NAME = os.environ.get("FRS_FACE_SET_NAME", "face_checkin_set")
    FRS_SIMILARITY_THRESHOLD = float(
        os.environ.get("FRS_SIMILARITY_THRESHOLD", "0.93")
    )
    FRS_TIMEOUT_SECONDS = float(os.environ.get("FRS_TIMEOUT_SECONDS", "3"))
    FRS_MAX_CONCURRENCY = int(os.environ.get("FRS_MAX_CONCURRENCY", "5"))

    OBS_ENDPOINT = os.environ.get(
        "OBS_ENDPOINT", "obs.cn-north-4.myhuaweicloud.com"
    )
    OBS_PUBLIC_ENDPOINT = os.environ.get(
        "OBS_PUBLIC_ENDPOINT", "obs.cn-north-4.myhuaweicloud.com"
    )
    OBS_BUCKET = os.environ.get("OBS_BUCKET", "")
    OBS_PRESIGN_EXPIRES = int(os.environ.get("OBS_PRESIGN_EXPIRES", "300"))

    IMAGE_MAX_BYTES = int(os.environ.get("IMAGE_MAX_BYTES", str(2 * 1024 * 1024)))
    IMAGE_MAX_SIDE = int(os.environ.get("IMAGE_MAX_SIDE", "1024"))
    IMAGE_MIN_FACE_SIDE = int(os.environ.get("IMAGE_MIN_FACE_SIDE", "100"))
    CHECKIN_IDEMPOTENCY_SECONDS = int(
        os.environ.get("CHECKIN_IDEMPOTENCY_SECONDS", "60")
    )
    CHECKIN_RATE_LIMIT = int(os.environ.get("CHECKIN_RATE_LIMIT", "20"))
    CHECKIN_RATE_WINDOW = int(os.environ.get("CHECKIN_RATE_WINDOW", "60"))
