from flask import current_app

from .faces import FaceService, build_face_service
from .storage import Storage, build_storage


def get_face_service() -> FaceService:
    service = current_app.extensions.get("face_service")
    if service is None:
        service = build_face_service(current_app.config)
        current_app.extensions["face_service"] = service
    return service


def get_storage() -> Storage:
    storage = current_app.extensions.get("storage")
    if storage is None:
        storage = build_storage(current_app.config)
        current_app.extensions["storage"] = storage
    return storage
