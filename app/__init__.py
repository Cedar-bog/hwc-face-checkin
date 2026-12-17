import logging

from flask import Flask, jsonify, request
from sqlalchemy import text

from .config import Config
from .extensions import db


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if app.config["APP_ENV"] == "production":
        secret = app.config.get("SECRET_KEY", "")
        if not secret or secret == "dev-only-change-me" or len(secret) < 32:
            raise RuntimeError("SECRET_KEY is not configured safely")

    db.init_app(app)
    from . import models  # noqa: F401
    from .api import checkin_bp, checkins_bp, persons_bp
    from .auth import bp as auth_bp
    from .pages import bp as pages_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(persons_bp)
    app.register_blueprint(checkin_bp)
    app.register_blueprint(checkins_bp)

    for config_key, extension_key in (
            ("FACE_SERVICE", "face_service"),
            ("STORAGE", "storage"),
    ):
        if config_key in app.config:
            app.extensions[extension_key] = app.config[config_key]

    from .ratelimit import SlidingWindowLimiter
    from .services.concurrency import ConcurrencyLimiter

    app.extensions["frs_limiter"] = ConcurrencyLimiter(
        app.config["FRS_MAX_CONCURRENCY"]
    )
    app.extensions["checkin_limiter"] = SlidingWindowLimiter(
        app.config["CHECKIN_RATE_LIMIT"],
        app.config["CHECKIN_RATE_WINDOW"],
    )

    _configure_logging(app)

    @app.get("/healthz")
    def healthz():
        try:
            db.session.execute(text("SELECT 1"))
        except Exception:
            app.logger.exception("database health check failed")
            return jsonify(status="error", database="error"), 503
        return jsonify(status="ok", database="ok")

    @app.errorhandler(413)
    def request_too_large(_err):
        if request.path.startswith("/api/"):
            return jsonify(error="request_too_large"), 413
        return "Request entity too large", 413

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify(error="not_found"), 404
        return "Not found", 404

    @app.errorhandler(500)
    def internal_error(_err):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify(error="internal_error"), 500
        return "Internal server error", 500

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; img-src 'self' https: data: blob:; "
            "script-src 'self'; style-src 'self'; connect-src 'self'; "
            "form-action 'self'",
        )
        if request.path == "/" or request.path.startswith(
                ("/api/", "/admin", "/login", "/account")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


def _configure_logging(app: Flask) -> None:
    if app.config.get("TESTING"):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
    )
    app.logger.handlers = [handler]
    app.logger.setLevel(logging.INFO)
