"""Live tests against a real hub. Skipped unless HUB_URL and HUB_KEY are set, plus image paths:
   HUB_SELFIE (a selfie), HUB_PORTRAIT (an ID portrait of the same person)."""
import os
import uuid

import pytest

from faceonlive import FaceOnLive

URL, KEY = os.environ.get("HUB_URL"), os.environ.get("HUB_KEY")
SELFIE, PORTRAIT = os.environ.get("HUB_SELFIE"), os.environ.get("HUB_PORTRAIT")
pytestmark = pytest.mark.skipif(not (URL and KEY and SELFIE and PORTRAIT), reason="set HUB_URL, HUB_KEY, HUB_SELFIE, HUB_PORTRAIT")


@pytest.fixture(scope="module")
def hub():
    with FaceOnLive(URL, KEY, retries=2) as h:
        yield h


def test_health_and_engines(hub):
    assert hub.health()["status"] == "ok"
    assert {e["engine"] for e in hub.engines()} >= {"face", "liveness"}


def test_compare_and_liveness(hub):
    assert hub.face_compare(SELFIE, PORTRAIT)["decision"] == "match"
    assert hub.face_liveness(SELFIE)["decision"] == "live"


def test_collection_lifecycle(hub):
    name = f"tmp-py-{uuid.uuid4().hex[:8]}"
    hub.create_collection(name)
    try:
        hub.enroll(name, SELFIE, "person-1")
        assert any(s["subject_id"] == "person-1" for s in hub.list_subjects(name))
        found = hub.search(name, PORTRAIT)
        assert "person-1" in str(found)
    finally:
        hub.delete_collection(name)
