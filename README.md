<p align="center">
  <a href="https://faceonlive.com/?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python"><img src="https://raw.githubusercontent.com/FaceOnLive/.github/main/profile/assets/faceonlive-banner.svg" alt="FaceOnLive" width="288" height="100"></a>
</p>

<p align="center">
  <a href="https://solutions.faceonlive.si/docs?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python#clients"><b>Read the docs</b></a> ·
  <a href="https://huggingface.co/FaceOnLive"><b>Try live demos</b></a> ·
  <a href="https://solutions.faceonlive.si/?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python"><b>Get a trial</b></a> ·
  <a href="https://faceonlive.com/contacts/?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python"><b>Talk to us</b></a>
</p>

# faceonlive-python: Python client for face recognition, liveness and ID verification APIs

Call face match, face liveness, ID document reading, document liveness, age estimation, 1:N face search and a one-call eKYC check from Python. `faceonlive-python` is a small, typed-by-docstring client (one dependency, `httpx`) for the FaceOnLive Identity Hub REST API, so a face-recognition or ID-verification backend is a few lines of code.

## Install

```bash
pip install git+https://github.com/FaceOnLive/faceonlive-python
```

Python 3.9 or newer. You need a running Identity Hub and an API key: see [Get the FaceOnLive Identity Hub](#get-the-faceonlive-identity-hub).

## Quick start

```python
from faceonlive import FaceOnLive

hub = FaceOnLive("http://127.0.0.1:8090", api_key="YOUR_KEY")   # or set FACEONLIVE_API_KEY

# 1:1 face match: selfie vs the portrait on an ID
match = hub.face_compare("selfie.jpg", "id_portrait.jpg")
print(match["decision"], match["similarity"])        # match 0.99

# passive face liveness (anti-spoofing)
print(hub.face_liveness("selfie.jpg")["decision"])    # live | spoof

# is this ID a genuine physical document?
print(hub.document_liveness("id_front.jpg")["decision"])   # genuine | suspected_attack

# read an ID card, passport or driver license
doc = hub.document_read("id_front.jpg", "id_back.jpg")
print(doc["document_name"], doc["fields"])

# the whole eKYC check in one call
result = hub.verify("id_front.jpg", "selfie.jpg")
print(result["decision"], [c["name"] for c in result["checks"]])
```

Images can be file paths, `bytes`, open binary files, or `{"base64": "..."}`.

## API

| Method | What it does |
|---|---|
| `health()`, `engines()` | Hub status and engine reachability |
| `face_compare(image1, image2)` | 1:1 face match |
| `face_liveness(image, threshold=None)` | Passive face liveness |
| `face_age(image, minimum_age=None)` | Age estimate, optionally checked against a minimum |
| `document_read(front, back=None, reveal_pii=False)` | ID card / passport / driver license OCR, MRZ and barcode |
| `document_liveness(image)` | Document authenticity: screen replay, printed copy, portrait replacement |
| `verify(document_front, selfie, ...)` | Read + document liveness + selfie liveness + face match |
| `create_collection`, `enroll`, `search`, `verify_subject`, `list_subjects`, `delete_subject`, `delete_collection` | 1:N face search and 1:1 subject verification |
| `upload_media`, `delete_media` | Upload an image once and reuse it |

Every method returns the hub's JSON. Errors raise `FaceOnLiveError` with `status`, `code`, `engine` and `request_id`. Pass `retries=2` to retry on `engine_unavailable` and 502/503/504. Personal data in document results is masked unless your API key allows PII and you pass `reveal_pii=True`.

```python
from faceonlive import FaceOnLive, FaceOnLiveError

try:
    hub.face_liveness("blurry.jpg")
except FaceOnLiveError as e:
    print(e.status, e.code, e.engine, e.request_id)
```

## Example: eKYC from the command line

[`examples/kyc_flow.py`](examples/kyc_flow.py) runs the full check and exits with status 3 when the decision is not `pass`:

```bash
python examples/kyc_flow.py id_front.jpg selfie.jpg
```

## Tests

```bash
pip install -e .[test]
pytest                      # offline tests with a mock transport
HUB_URL=... HUB_KEY=... HUB_SELFIE=selfie.jpg HUB_PORTRAIT=id_portrait.jpg pytest   # adds live tests
```

## FAQ

**How do I add face verification to a Python backend?**
Install the client, point it at your hub and call `face_compare` with the selfie and the ID portrait. Combine it with `face_liveness` so a photo of a photo cannot pass.

**How do I read a passport or ID card in Python?**
`document_read` returns the document name and structured fields (OCR, MRZ and barcode data). To parse an MRZ you already have as text, see [mrz-parser](https://github.com/FaceOnLive/mrz-parser).

**Does it send my images to a cloud?**
The client sends images only to the hub URL you give it. A hub runs on your own servers, so images stay in your infrastructure.

**Is there a Node.js client?**
Yes: [faceonlive-node](https://github.com/FaceOnLive/faceonlive-node). Java, C#, Go and PHP are in [faceonlive-clients](https://github.com/FaceOnLive/faceonlive-clients).

## Related repositories

| Need | Repository |
|---|---|
| Read ID cards, passports and driver licenses (OCR, MRZ) | [ID-Card-Passport-Recognition-SDK-Linux](https://github.com/FaceOnLive/ID-Card-Passport-Recognition-SDK-Linux) |
| Face liveness / anti-spoofing | [Face-Liveness-Detection-SDK-Linux](https://github.com/FaceOnLive/Face-Liveness-Detection-SDK-Linux) |
| Face recognition and 1:N search | [Face-Recognition-SDK-Linux](https://github.com/FaceOnLive/Face-Recognition-SDK-Linux) |
| ID document liveness and forensics | [ID-Document-Liveness-Detection-SDK-Linux](https://github.com/FaceOnLive/ID-Document-Liveness-Detection-SDK-Linux) |
| Identity verification for AI agents (MCP) | [IDV-Agent](https://github.com/FaceOnLive/IDV-Agent) |
| MRZ parsing library | [mrz-parser](https://github.com/FaceOnLive/mrz-parser) |
| Node.js client | [faceonlive-node](https://github.com/FaceOnLive/faceonlive-node) |
| eKYC reference app | [ekyc-reference-app](https://github.com/FaceOnLive/ekyc-reference-app) |

## Get the FaceOnLive Identity Hub

This project talks to the FaceOnLive Identity Hub REST API (`/api/v1`), which ships with every FaceOnLive solution: face match, liveness, ID document reading and verification, and face search, running on your own servers.

- [Request a trial](https://solutions.faceonlive.si/?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python): describe what you are building and get a licensed solution to test.
- Prefer not to host anything? See the [hosted API option](https://solutions.faceonlive.si/hosted-api?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python).
- [Talk to us](https://faceonlive.com/contacts/?utm_source=github&utm_medium=readme&utm_campaign=faceonlive-python) about licensing and volume.
