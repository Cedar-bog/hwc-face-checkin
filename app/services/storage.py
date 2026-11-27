from typing import Protocol

from obs import ObsClient, PutObjectHeader


class StorageError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


class Storage(Protocol):
    def ensure_bucket(self) -> None: ...

    def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> None: ...

    def presign(self, key: str, expires: int = 300) -> str: ...

    def delete(self, key: str) -> None: ...


class ObsStorage:
    def __init__(
        self,
        endpoint: str,
        public_endpoint: str,
        ak: str,
        sk: str,
        bucket: str,
        region: str,
        timeout: int = 10,
    ):
        common = {
            "access_key_id": ak,
            "secret_access_key": sk,
            "is_secure": True,
            "signature": "obs",
            "region": region,
            "timeout": timeout,
            "max_retry_count": 2,
        }
        self.bucket = bucket
        self.region = region
        self._upload_client = ObsClient(server=endpoint, **common)
        self._sign_client = ObsClient(server=public_endpoint, **common)

    def ensure_bucket(self) -> None:
        result = self._upload_client.headBucket(self.bucket)
        if result.status == 404:
            result = self._upload_client.createBucket(self.bucket, location=self.region)
            if result.status >= 300 and result.status != 409:
                raise StorageError("service_unavailable", _detail(result))
            return
        if result.status >= 300:
            raise StorageError("service_unavailable", _detail(result))

    def put(self, key: str, data: bytes, content_type: str = "image/jpeg") -> None:
        result = self._upload_client.putObject(
            self.bucket,
            key,
            data,
            headers=PutObjectHeader(contentType=content_type),
        )
        if result.status >= 300:
            raise StorageError("service_unavailable", _detail(result))

    def presign(self, key: str, expires: int = 300) -> str:
        result = self._sign_client.createSignedUrl(
            "GET", self.bucket, key, expires=expires
        )
        signed_url = getattr(result, "signedUrl", None)
        if not signed_url:
            raise StorageError("service_unavailable", _detail(result))
        return signed_url

    def delete(self, key: str) -> None:
        result = self._upload_client.deleteObject(self.bucket, key)
        if result.status >= 300 and result.status != 404:
            raise StorageError("service_unavailable", _detail(result))

    def list_keys(self, prefix: str = "") -> list[str]:
        keys: list[str] = []
        marker = None
        while True:
            result = self._upload_client.listObjects(
                self.bucket,
                prefix=prefix or None,
                marker=marker,
                max_keys=1000,
            )
            if result.status == 404:
                return keys
            if result.status >= 300:
                raise StorageError("service_unavailable", _detail(result))
            body = result.body
            keys.extend(item.key for item in (body.contents or []))
            if not body.is_truncated:
                break
            marker = body.next_marker
        return keys

    def delete_bucket(self) -> None:
        result = self._upload_client.deleteBucket(self.bucket)
        if result.status >= 300 and result.status != 404:
            raise StorageError("service_unavailable", _detail(result))


def _detail(result) -> str:
    status = getattr(result, "status", "?")
    reason = getattr(result, "reason", "")
    message = getattr(result, "errorMessage", "")
    return f"{status} {reason} {message}".strip()


def build_storage(config) -> ObsStorage:
    ak = config.get("HUAWEICLOUD_AK", "")
    sk = config.get("HUAWEICLOUD_SK", "")
    bucket = config.get("OBS_BUCKET", "")
    if not ak or not sk:
        raise RuntimeError("HUAWEICLOUD_AK and HUAWEICLOUD_SK are required")
    if not bucket:
        raise RuntimeError("OBS_BUCKET is required")
    return ObsStorage(
        endpoint=config["OBS_ENDPOINT"],
        public_endpoint=config.get(
            "OBS_PUBLIC_ENDPOINT", config["OBS_ENDPOINT"]
        ),
        ak=ak,
        sk=sk,
        bucket=bucket,
        region=config["HUAWEICLOUD_REGION"],
    )
