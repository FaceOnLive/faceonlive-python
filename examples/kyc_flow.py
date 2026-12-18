"""Run a full eKYC check: read the ID, check it is genuine, check the selfie is live, match the faces.

    export FACEONLIVE_URL=http://127.0.0.1:8090 FACEONLIVE_API_KEY=...
    python examples/kyc_flow.py id_front.jpg selfie.jpg [id_back.jpg]
"""
import os
import sys

from faceonlive import FaceOnLive, FaceOnLiveError

if len(sys.argv) < 3:
    sys.exit(__doc__)

hub = FaceOnLive(os.environ.get("FACEONLIVE_URL", "http://127.0.0.1:8090"), retries=2)
try:
    result = hub.verify(sys.argv[1], sys.argv[2], document_back=sys.argv[3] if len(sys.argv) > 3 else None)
except FaceOnLiveError as e:
    sys.exit(f"hub error: {e}")

print("decision:", result["decision"])
for check in result["checks"]:
    print(f"  {'ok  ' if check['passed'] else 'FAIL'} {check['name']}: {check['detail']}")
print("face match similarity:", result["face_match"]["similarity"])
sys.exit(0 if result["decision"] == "pass" else 3)
