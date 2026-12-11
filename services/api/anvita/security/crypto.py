"""Envelope encryption for credentials at rest (AES-256-GCM).

Format: version(1) || nonce(12) || ciphertext+tag. The workspace id is bound as associated data so a
ciphertext copied to another tenant's row fails to decrypt.
"""

import base64
import json
import os
import uuid
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import get_settings

VERSION = b"\x01"


def _key() -> bytes:
    raw = get_settings().master_key.get_secret_value()
    key = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    if len(key) != 32:
        raise RuntimeError("ANVITA_MASTER_KEY must decode to 32 bytes")
    return key


def encrypt_json(data: dict[str, Any], workspace_id: uuid.UUID) -> bytes:
    nonce = os.urandom(12)
    ct = AESGCM(_key()).encrypt(nonce, json.dumps(data, sort_keys=True).encode(), workspace_id.bytes)
    return VERSION + nonce + ct


def decrypt_json(blob: bytes, workspace_id: uuid.UUID) -> dict[str, Any]:
    if not blob or blob[:1] != VERSION:
        raise ValueError("unknown ciphertext version")
    nonce, ct = blob[1:13], blob[13:]
    return json.loads(AESGCM(_key()).decrypt(nonce, ct, workspace_id.bytes))
