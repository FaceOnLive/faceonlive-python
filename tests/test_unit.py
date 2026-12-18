"""Offline tests: a mock transport stands in for the hub."""
import base64
import json

import httpx
import pytest

from faceonlive import FaceOnLive, FaceOnLiveError


def make(handler, **kw):
    return FaceOnLive("http://hub.test", api_key="k", client=httpx.Client(transport=httpx.MockTransport(handler)), **kw)


def test_auth_header_and_multipart_fields():
    seen = {}

    def handler(req: httpx.Request):
        seen["auth"] = req.headers["authorization"]
        seen["ctype"] = req.headers["content-type"]
        seen["body"] = req.content
        seen["url"] = str(req.url)
        return httpx.Response(200, json={"decision": "match", "similarity": 0.99})

    out = make(handler).face_compare(b"AAAA", b"BBBB")
    assert out["decision"] == "match"
    assert seen["auth"] == "Bearer k" and seen["url"] == "http://hub.test/api/v1/face/compare"
    assert seen["ctype"].startswith("multipart/form-data")
    assert b'name="image1"' in seen["body"] and b'name="image2"' in seen["body"]


def test_optional_form_fields_are_sent_only_when_set():
    bodies = []

    def handler(req):
        bodies.append(req.content)
        return httpx.Response(200, json={"decision": "live"})

    hub = make(handler)
    hub.face_liveness(b"x")
    hub.face_liveness(b"x", threshold=0.8)
    assert b'name="threshold"' not in bodies[0]
    assert b'name="threshold"' in bodies[1] and b"0.8" in bodies[1]


def test_document_read_booleans_and_back():
    def handler(req):
        body = req.content
        assert b'name="front"' in body and b'name="back"' in body
        assert b'name="reveal_pii"' in body and b"true" in body
        return httpx.Response(200, json={"status": "ok"})

    assert make(handler).document_read(b"f", b"b", reveal_pii=True)["status"] == "ok"


def test_base64_image_mapping():
    raw = b"\xff\xd8\xff-fake-jpeg"
    got = {}

    def handler(req):
        got["body"] = req.content
        return httpx.Response(200, json={"decision": "genuine"})

    make(handler).document_liveness({"base64": base64.b64encode(raw).decode()})
    assert raw in got["body"]


def test_error_mapping():
    def handler(req):
        return httpx.Response(503, json={"error": {"code": "engine_unavailable", "message": "engine timed out", "engine": "face"}, "request_id": "r1"})

    with pytest.raises(FaceOnLiveError) as ei:
        make(handler).face_age(b"x")
    e = ei.value
    assert (e.status, e.code, e.engine, e.request_id) == (503, "engine_unavailable", "face", "r1")


def test_non_json_error_body():
    with pytest.raises(FaceOnLiveError) as ei:
        make(lambda r: httpx.Response(502, text="Bad gateway")).health()
    assert ei.value.status == 502 and "Bad gateway" in ei.value.message


def test_retry_on_engine_unavailable_then_success(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(503, json={"error": {"code": "engine_unavailable", "message": "slow"}})
        return httpx.Response(200, json={"decision": "live"})

    assert make(handler, retries=2).face_liveness(b"x")["decision"] == "live" and calls["n"] == 3


def test_no_retry_by_default_and_not_for_client_errors():
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(400, json={"error": {"code": "invalid_request", "message": "bad"}})

    with pytest.raises(FaceOnLiveError):
        make(handler, retries=3).face_liveness(b"x")
    assert calls["n"] == 1


def test_204_and_collections_json_body():
    seen = []

    def handler(req):
        seen.append((req.method, req.url.path, req.content))
        return httpx.Response(204) if req.method == "DELETE" else httpx.Response(201, json={"name": "staff"})

    hub = make(handler)
    assert hub.create_collection("staff")["name"] == "staff"
    assert json.loads(seen[0][2]) == {"name": "staff"}
    assert hub.delete_collection("staff") is None
    assert seen[1][:2] == ("DELETE", "/api/v1/collections/staff")


def test_timeout_maps_to_error():
    def handler(req):
        raise httpx.ReadTimeout("slow", request=req)

    with pytest.raises(FaceOnLiveError) as ei:
        make(handler).health()
    assert ei.value.code == "timeout"
