"""Synchronous client for the FaceOnLive Identity Hub REST API (``/api/v1``)."""
from __future__ import annotations

import base64
import os
import time
from pathlib import Path
from typing import Any, BinaryIO, Mapping, Optional, Union

import httpx

from .errors import FaceOnLiveError

Image = Union[str, os.PathLike, bytes, bytearray, BinaryIO, Mapping[str, str]]
"""An image: a file path, raw bytes, an open binary file, or ``{"base64": "..."}``."""

_RETRY_CODES = {502, 503, 504}


def _file_part(image: Image, name: str = "image"):
    """Turn an Image into an httpx ``files`` value (filename, content, content-type)."""
    if isinstance(image, Mapping):
        b64 = image.get("base64") or image.get("image_base64")
        if not b64:
            raise ValueError("image mapping needs a 'base64' key")
        return (f"{name}.jpg", base64.b64decode(b64), "application/octet-stream")
    if isinstance(image, (bytes, bytearray)):
        return (f"{name}.jpg", bytes(image), "application/octet-stream")
    if hasattr(image, "read"):
        return (getattr(image, "name", f"{name}.jpg").split("/")[-1], image.read(), "application/octet-stream")
    path = Path(os.fspath(image))
    return (path.name, path.read_bytes(), "application/octet-stream")


def _form(**fields: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in fields.items():
        if value is None:
            continue
        out[key] = ("true" if value else "false") if isinstance(value, bool) else str(value)
    return out


class FaceOnLive:
    """Client for a FaceOnLive Identity Hub.

    >>> hub = FaceOnLive("http://127.0.0.1:8090", api_key="...")
    >>> hub.face_compare("selfie.jpg", "id_portrait.jpg")["decision"]
    'match'

    Every method returns the hub's JSON as a ``dict`` (or ``list``) and raises :class:`FaceOnLiveError` on an
    error response. ``retries`` re-sends a request after a 502/503/504 or an ``engine_unavailable`` answer.
    """

    def __init__(self, base_url: str = "http://127.0.0.1:8090", api_key: Optional[str] = None, *,
                 timeout: float = 60.0, retries: int = 0, client: Optional[httpx.Client] = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("FACEONLIVE_API_KEY")
        self.retries = max(0, retries)
        self._client = client or httpx.Client(timeout=timeout)

    # -- plumbing ----------------------------------------------------------------------------------------------
    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "FaceOnLive":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def _request(self, method: str, path: str, *, files=None, data=None, json=None, params=None, ok=(200, 201)):
        url = f"{self.base_url}/api/v1{path}"
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        attempt = 0
        while True:
            try:
                resp = self._client.request(method, url, headers=headers, files=files, data=data, json=json, params=params)
            except httpx.TimeoutException as e:
                raise FaceOnLiveError(f"request timed out: {e}", code="timeout") from e
            except httpx.HTTPError as e:
                raise FaceOnLiveError(f"request failed: {e}", code="transport_error") from e
            if resp.status_code in ok or resp.status_code == 204:
                return None if resp.status_code == 204 or not resp.content else resp.json()
            err = self._error(resp)
            if attempt < self.retries and (resp.status_code in _RETRY_CODES or err.code == "engine_unavailable"):
                attempt += 1
                time.sleep(min(0.5 * 2 ** (attempt - 1), 4.0))
                continue
            raise err

    @staticmethod
    def _error(resp: httpx.Response) -> FaceOnLiveError:
        try:
            body = resp.json()
        except ValueError:
            body = {}
        e = body.get("error") if isinstance(body, dict) else None
        if isinstance(e, dict):
            return FaceOnLiveError(e.get("message") or resp.reason_phrase, status=resp.status_code,
                                   code=e.get("code") or "error", engine=e.get("engine"),
                                   request_id=body.get("request_id"))
        return FaceOnLiveError(resp.text[:200] or resp.reason_phrase, status=resp.status_code)

    # -- system ------------------------------------------------------------------------------------------------
    def health(self) -> dict:
        return self._request("GET", "/health")

    def engines(self) -> list:
        return self._request("GET", "/engines")

    # -- face --------------------------------------------------------------------------------------------------
    def face_compare(self, image1: Image, image2: Image) -> dict:
        """1:1 face match. ``decision`` is ``match`` or ``no_match``; ``similarity`` is 0..1."""
        return self._request("POST", "/face/compare", files={"image1": _file_part(image1, "image1"), "image2": _file_part(image2, "image2")})

    def face_liveness(self, image: Image, *, threshold: Optional[float] = None) -> dict:
        """Passive face liveness. ``decision`` is ``live`` or ``spoof``."""
        return self._request("POST", "/face/liveness", files={"image": _file_part(image)}, data=_form(threshold=threshold))

    def face_age(self, image: Image, *, minimum_age: Optional[int] = None, threshold: Optional[float] = None) -> dict:
        """Age estimation, optionally checked against ``minimum_age``."""
        return self._request("POST", "/face/age", files={"image": _file_part(image)}, data=_form(minimum_age=minimum_age, threshold=threshold))

    # -- documents ---------------------------------------------------------------------------------------------
    def document_read(self, front: Image, back: Optional[Image] = None, *, reveal_pii: bool = False, include_images: bool = False) -> dict:
        """Read an ID card, passport or driver license (OCR, MRZ, barcode). Values are masked unless the key allows PII."""
        files = {"front": _file_part(front, "front")}
        if back is not None:
            files["back"] = _file_part(back, "back")
        return self._request("POST", "/documents/read", files=files, data=_form(reveal_pii=reveal_pii, include_images=include_images))

    def document_liveness(self, image: Image, *, threshold: Optional[float] = None) -> dict:
        """Document authenticity: screen replay, printed copy, portrait replacement. ``decision``: genuine / suspected_attack."""
        return self._request("POST", "/documents/liveness", files={"image": _file_part(image)}, data=_form(threshold=threshold))

    def verify(self, document_front: Image, selfie: Image, *, document_back: Optional[Image] = None,
               check_document_liveness: Optional[bool] = None, reveal_pii: bool = False) -> dict:
        """Full eKYC check in one call: read the document, check it is genuine, check the selfie is live, match the faces."""
        files = {"document_front": _file_part(document_front, "document_front"), "selfie": _file_part(selfie, "selfie")}
        if document_back is not None:
            files["document_back"] = _file_part(document_back, "document_back")
        return self._request("POST", "/verify", files=files, data=_form(check_document_liveness=check_document_liveness, reveal_pii=reveal_pii))

    # -- face search (1:N) -------------------------------------------------------------------------------------
    def create_collection(self, name: str) -> dict:
        return self._request("POST", "/collections", json={"name": name})

    def list_collections(self) -> list:
        return self._request("GET", "/collections")

    def get_collection(self, name: str) -> dict:
        return self._request("GET", f"/collections/{name}")

    def delete_collection(self, name: str) -> None:
        self._request("DELETE", f"/collections/{name}")

    def enroll(self, collection: str, image: Image, subject_id: str, *, replace: Optional[bool] = None) -> dict:
        return self._request("POST", f"/collections/{collection}/subjects", files={"image": _file_part(image)},
                             data=_form(subject_id=subject_id, replace=replace))

    def list_subjects(self, collection: str, *, limit: Optional[int] = None, offset: Optional[int] = None) -> list:
        return self._request("GET", f"/collections/{collection}/subjects", params=_form(limit=limit, offset=offset))

    def delete_subject(self, collection: str, subject_id: str) -> None:
        self._request("DELETE", f"/collections/{collection}/subjects/{subject_id}")

    def search(self, collection: str, image: Image, *, top_k: Optional[int] = None, threshold: Optional[float] = None) -> dict:
        """Find a face in a collection (1:N)."""
        return self._request("POST", f"/collections/{collection}/search", files={"image": _file_part(image)}, data=_form(top_k=top_k, threshold=threshold))

    def verify_subject(self, collection: str, subject_id: str, image: Image) -> dict:
        """1:1 check of a probe photo against one enrolled subject."""
        return self._request("POST", f"/collections/{collection}/subjects/{subject_id}/verify", files={"image": _file_part(image)})

    # -- media -------------------------------------------------------------------------------------------------
    def upload_media(self, file: Image) -> dict:
        return self._request("POST", "/media", files={"file": _file_part(file, "file")})

    def delete_media(self, media_id: str) -> None:
        self._request("DELETE", f"/media/{media_id}")
