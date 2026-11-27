import time
from dataclasses import dataclass
from typing import Protocol

from huaweicloudsdkcore.auth.credentials import BasicCredentials
from huaweicloudsdkcore.exceptions.exceptions import (
    CallTimeoutException,
    ClientRequestException,
    ConnectionException,
    RequestTimeoutException,
    SdkException,
    ServerResponseException,
)
from huaweicloudsdkcore.http.http_config import HttpConfig
from huaweicloudsdkfrs.v2 import FrsClient
from huaweicloudsdkfrs.v2.model import (
    AddFacesBase64Req,
    AddFacesByBase64Request,
    CreateFaceSetReq,
    CreateFaceSetRequest,
    DeleteFaceByFaceIdRequest,
    DeleteFaceSetRequest,
    DetectFaceByBase64Request,
    FaceDetectBase64Req,
    FaceSearchBase64Req,
    SearchFaceByBase64Request,
    ShowFaceSetRequest,
)
from huaweicloudsdkfrs.v2.region.frs_region import FrsRegion

from .images import to_base64


class FaceError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class DetectedFace:
    width: int
    height: int
    quality: float | None = None


@dataclass(frozen=True)
class SearchHit:
    face_id: str
    external_image_id: str
    similarity: float


class FaceService(Protocol):
    def ensure_face_set(self) -> None: ...

    def detect(self, image: bytes) -> list[DetectedFace]: ...

    def add_face(self, image: bytes, external_image_id: str) -> str: ...

    def search(self, image: bytes, threshold: float) -> SearchHit | None: ...

    def delete_face(self, face_id: str) -> None: ...


class FrsFaceService:
    def __init__(
        self,
        region: str,
        endpoint: str,
        ak: str,
        sk: str,
        face_set_name: str,
        timeout: float = 3,
        project_id: str = "",
    ):
        credentials = BasicCredentials(ak, sk, project_id or None)
        http_config = HttpConfig(timeout=(timeout, timeout), retry_times=0)
        self._client = (
            FrsClient.new_builder()
            .with_credentials(credentials)
            .with_region(FrsRegion.value_of(region))
            .with_endpoint(endpoint)
            .with_http_config(http_config)
            .build()
        )
        self.face_set_name = face_set_name
        self.timeout = timeout

    def ensure_face_set(self) -> None:
        try:
            self._client.show_face_set(
                ShowFaceSetRequest(face_set_name=self.face_set_name)
            )
            return
        except ClientRequestException as exc:
            if not _is_face_set_missing(exc):
                raise FaceError(_map_client_error(exc), _detail(exc)) from exc

        try:
            self._client.create_face_set(
                CreateFaceSetRequest(
                    body=CreateFaceSetReq(
                        face_set_name=self.face_set_name,
                        face_set_capacity=10000,
                    )
                )
            )
        except ClientRequestException as exc:
            if _is_face_set_conflict(exc):
                return
            raise FaceError(_map_client_error(exc), _detail(exc)) from exc
        except SdkException as exc:
            raise FaceError("service_unavailable", str(exc)) from exc

    def detect(self, image: bytes) -> list[DetectedFace]:
        request = DetectFaceByBase64Request(
            body=FaceDetectBase64Req(
                image_base64=to_base64(image),
                attributes="12",
            )
        )
        response = self._call(lambda: self._client.detect_face_by_base64(request))
        faces: list[DetectedFace] = []
        for face in response.faces or []:
            box = face.bounding_box
            if box is None:
                continue
            quality = None
            if face.attributes and face.attributes.quality:
                quality = face.attributes.quality.total_score
            faces.append(
                DetectedFace(
                    width=int(box.width or 0),
                    height=int(box.height or 0),
                    quality=float(quality) if quality is not None else None,
                )
            )
        return faces

    def add_face(self, image: bytes, external_image_id: str) -> str:
        request = AddFacesByBase64Request(
            face_set_name=self.face_set_name,
            body=AddFacesBase64Req(
                image_base64=to_base64(image),
                external_image_id=external_image_id,
                single=True,
            ),
        )
        response = self._call(lambda: self._client.add_faces_by_base64(request))
        if not response.faces:
            raise FaceError("invalid_photo", "no face returned after add")
        return response.faces[0].face_id

    def search(self, image: bytes, threshold: float) -> SearchHit | None:
        request = SearchFaceByBase64Request(
            face_set_name=self.face_set_name,
            body=FaceSearchBase64Req(
                image_base64=to_base64(image),
                top_n=1,
                threshold=threshold,
            ),
        )
        response = self._call(lambda: self._client.search_face_by_base64(request))
        if not response.faces:
            return None
        hit = response.faces[0]
        return SearchHit(
            face_id=hit.face_id or "",
            external_image_id=hit.external_image_id or "",
            similarity=float(hit.similarity or 0),
        )

    def delete_face(self, face_id: str) -> None:
        request = DeleteFaceByFaceIdRequest(
            face_set_name=self.face_set_name,
            face_id=face_id,
        )
        try:
            self._call(lambda: self._client.delete_face_by_face_id(request))
        except FaceError as exc:
            if exc.code == "not_found":
                return
            raise

    def delete_face_set(self) -> None:
        try:
            self._client.delete_face_set(
                DeleteFaceSetRequest(face_set_name=self.face_set_name)
            )
        except ClientRequestException as exc:
            if exc.status_code == 404 or (exc.error_code or "").endswith("0501"):
                return
            raise FaceError(_map_client_error(exc), _detail(exc)) from exc
        except SdkException as exc:
            raise FaceError("service_unavailable", str(exc)) from exc

    def _call(self, func):
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                return func()
            except ClientRequestException as exc:
                code = _map_client_error(exc)
                if code == "service_unavailable" and attempt == 0:
                    last_error = exc
                    time.sleep(0.2)
                    continue
                raise FaceError(code, _detail(exc)) from exc
            except (ServerResponseException, CallTimeoutException,
                    RequestTimeoutException, ConnectionException) as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                raise FaceError("service_unavailable", str(exc)) from exc
            except SdkException as exc:
                raise FaceError("service_error", str(exc)) from exc
        raise FaceError("service_unavailable", str(last_error))


def _detail(exc: Exception) -> str:
    code = getattr(exc, "error_code", "")
    message = getattr(exc, "error_msg", "")
    return f"{code} {message}".strip()


def _map_client_error(exc: ClientRequestException) -> str:
    if exc.status_code == 404:
        return "not_found"
    if exc.status_code == 400:
        return "invalid_photo"
    if exc.status_code == 429:
        return "rate_limited"
    if exc.status_code >= 500:
        return "service_unavailable"
    return "service_error"


def _is_face_set_missing(exc: ClientRequestException) -> bool:
    return exc.status_code == 404 or (exc.error_code or "").endswith("0501")


def _is_face_set_conflict(exc: ClientRequestException) -> bool:
    return exc.status_code == 409 or (exc.error_code or "").endswith("0502")


def build_face_service(config) -> FrsFaceService:
    ak = config.get("HUAWEICLOUD_AK", "")
    sk = config.get("HUAWEICLOUD_SK", "")
    if not ak or not sk:
        raise RuntimeError("HUAWEICLOUD_AK and HUAWEICLOUD_SK are required")
    return FrsFaceService(
        region=config["HUAWEICLOUD_REGION"],
        endpoint=config["FRS_ENDPOINT"],
        ak=ak,
        sk=sk,
        face_set_name=config["FRS_FACE_SET_NAME"],
        timeout=float(config.get("FRS_TIMEOUT_SECONDS", 3)),
        project_id=config.get("HUAWEICLOUD_PROJECT_ID", ""),
    )
