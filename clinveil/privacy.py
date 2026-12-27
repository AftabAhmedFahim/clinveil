"""De-identification helpers: HMAC secret management and patient pseudonymization."""

import hashlib
import hmac
import os
import secrets
from pathlib import Path

from clinveil.config import DEFAULT_SECRET_FILENAME, SECRET_ENV_VAR

PSEUDONYM_PREFIX = "P_"
PSEUDONYM_HEX_LEN = 16


def load_or_create_secret(out_dir: Path | None = None) -> bytes:
    """Return the HMAC secret from CLINVEIL_SECRET or a git-ignored key file.

    If CLINVEIL_SECRET is unset and the key file does not exist yet, a random
    32-byte hex key is generated once and written to the key file.
    """
    env_value = os.environ.get(SECRET_ENV_VAR, "").strip()
    if env_value:
        return env_value.encode("utf-8")

    key_path = (out_dir or Path(".")) / DEFAULT_SECRET_FILENAME
    if key_path.exists():
        stored = key_path.read_text(encoding="utf-8").strip()
        if stored:
            return stored.encode("utf-8")

    key_path.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32)
    key_path.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def pseudonymize(raw_id: str, secret: bytes) -> str:
    """Convert a raw patient ID into a stable HMAC-SHA256 pseudonym.

    Returns an empty string for blank IDs so blanks are never hashed into
    synthetic pseudonyms.
    """
    cleaned = raw_id.strip()
    if not cleaned:
        return ""
    digest = hmac.new(secret, cleaned.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{PSEUDONYM_PREFIX}{digest[:PSEUDONYM_HEX_LEN]}"
