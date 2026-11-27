import uuid

from .faces import DetectedFace, SearchHit


class FakeFaceService:
    def __init__(self):
        self.faces: dict[str, str] = {}
        self.detect_result = [DetectedFace(width=200, height=200, quality=0.9)]
        self.detect_error = None
        self.search_result: SearchHit | None = None
        self.search_error = None
        self.deleted: list[str] = []

    def ensure_face_set(self) -> None:
        return None

    def detect(self, image: bytes) -> list[DetectedFace]:
        if self.detect_error is not None:
            raise self.detect_error
        return list(self.detect_result)

    def add_face(self, image: bytes, external_image_id: str) -> str:
        face_id = f"face-{uuid.uuid4()}"
        self.faces[face_id] = external_image_id
        return face_id

    def search(self, image: bytes, threshold: float) -> SearchHit | None:
        if self.search_error is not None:
            raise self.search_error
        return self.search_result

    def delete_face(self, face_id: str) -> None:
        self.deleted.append(face_id)
        self.faces.pop(face_id, None)


class FakeStorage:
    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def ensure_bucket(self) -> None:
        return None

    def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> None:
        self.objects[key] = data

    def presign(self, key: str, expires: int = 300) -> str:
        return f"https://fake-obs.local/{key}"

    def delete(self, key: str) -> None:
        self.objects.pop(key, None)
