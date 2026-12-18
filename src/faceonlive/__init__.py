"""FaceOnLive Identity Hub client: face match, liveness, ID document reading, verification and face search."""
from .client import FaceOnLive, Image
from .errors import FaceOnLiveError

__all__ = ["FaceOnLive", "FaceOnLiveError", "Image"]
__version__ = "0.1.0"
