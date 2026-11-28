"""Where cleaned research images are kept: implemented in ``app.integrations.research_store``."""

import uuid
from typing import Protocol


class ImageStore(Protocol):
    def put(self, upload_id: uuid.UUID, png: bytes) -> None: ...

    def get(self, upload_id: uuid.UUID) -> bytes: ...
