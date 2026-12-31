"""The hash, the encoding and the timestamp that records are made with.

Records in people's projects carry ids computed here, so none of the three
may change (tests/test_one_product.py holds the values).
"""

import hashlib
import json
from datetime import UTC, datetime
from typing import Annotated

from pydantic import Field

Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
Commit = Annotated[str, Field(pattern=r"^[a-f0-9]{40}$")]
Text = Annotated[str, Field(min_length=1)]


def digest(data: bytes):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def now():
    return datetime.now(UTC).isoformat()
