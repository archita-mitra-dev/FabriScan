"""Maruti FabriScan - Cryptographic Audit Hashing Engine.
Implements deterministic canonical JSON serialization and SHA-256 hashing conforming
to IATF 16949 Section 8.5.2 and SRS NFR-SEC-01.
"""

import hashlib
import json
from typing import Any, Dict, Optional
from decimal import Decimal
from uuid import UUID
from datetime import datetime


def _canonical_normalizer(obj: Any) -> Any:
    """Normalizes object types for deterministic JSON serialization."""
    if isinstance(obj, dict):
        return {k: _canonical_normalizer(v) for k, v in sorted(obj.items())}
    elif isinstance(obj, (list, tuple)):
        return [_canonical_normalizer(item) for item in obj]
    elif isinstance(obj, (datetime,)):
        # Normalize datetime to UTC ISO string with trailing Z or +00:00
        if obj.tzinfo is None:
            from datetime import timezone
            obj = obj.replace(tzinfo=timezone.utc)
        return obj.isoformat()
    elif isinstance(obj, UUID):
        return str(obj)
    elif isinstance(obj, Decimal):
        # Format decimal without exponent and with normalized precision
        return float(obj)
    elif isinstance(obj, float):
        # Round to 6 decimals for deterministic floating-point representation
        return round(obj, 6)
    return obj


def canonical_json(data: Dict[str, Any]) -> str:
    """Produces deterministic canonical JSON string:
    - Keys sorted lexicographically
    - Compact separators (no whitespace around commas/colons)
    - UTF-8 compatible
    """
    normalized = _canonical_normalizer(data)
    return json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False
    )


def compute_sha256(data: Dict[str, Any]) -> str:
    """Computes deterministic 64-character hex SHA-256 digest from structured event data."""
    canonical_str = canonical_json(data)
    return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()


def compute_chained_sha256(data: Dict[str, Any], previous_hash: Optional[str]) -> str:
    """Computes cryptographic hash-chain digest:
    hash[n] = SHA-256( canonical_json(event[n]) + (hash[n-1] or "GENESIS") )
    """
    canonical_str = canonical_json(data)
    prev = previous_hash if previous_hash else "GENESIS_ROOT_HASH_00000000000000000000000000000000000000000000000000"
    combined = f"{canonical_str}:{prev}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()
