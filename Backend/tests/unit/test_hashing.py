"""Maruti FabriScan - Unit Tests for Cryptographic Audit Hashing.
Specification: MSIL-FS-SRS-2026-V1.0 Section 6.3 (NFR-SEC-01) & Sections 25, 27.
"""

from app.utils.hashing import canonical_json, compute_sha256, compute_chained_sha256


def test_canonical_json_key_sorting():
    """Keys must be serialized in deterministic alphabetical order regardless of input order."""
    dict1 = {"b": 2, "a": 1, "c": 3}
    dict2 = {"c": 3, "a": 1, "b": 2}

    json1 = canonical_json(dict1)
    json2 = canonical_json(dict2)

    assert json1 == json2
    assert json1 == '{"a":1,"b":2,"c":3}'


def test_canonical_json_compact_formatting():
    """No unnecessary whitespace around colons or commas."""
    payload = {"station": "STATION_04", "speed": 0.85}
    canonical = canonical_json(payload)
    assert " " not in canonical
    assert canonical == '{"speed":0.85,"station":"STATION_04"}'


def test_compute_sha256_digest():
    """Verifies that compute_sha256 returns a 64-character lowercase hex digest."""
    payload = {"batch_id": "BATCH_9941A", "defect_class": "scratches", "severity": "CRITICAL"}
    digest1 = compute_sha256(payload)

    assert len(digest1) == 64
    assert digest1.islower()

    # Re-computing with altered key order produces identical hash
    payload_reordered = {"severity": "CRITICAL", "batch_id": "BATCH_9941A", "defect_class": "scratches"}
    digest2 = compute_sha256(payload_reordered)
    assert digest1 == digest2


def test_hash_chaining():
    """Verifies that hash[n] = SHA256(canonical[n] + hash[n-1])."""
    event1 = {"event": "INSPECTION", "index": 1}
    event2 = {"event": "INSPECTION", "index": 2}

    hash1 = compute_chained_sha256(event1, None)
    hash2 = compute_chained_sha256(event2, hash1)

    assert len(hash1) == 64
    assert len(hash2) == 64
    assert hash1 != hash2

    # If event1 is tampered with, hash2 will no longer match
    event1_tampered = {"event": "INSPECTION", "index": 1, "tampered": True}
    hash1_tampered = compute_chained_sha256(event1_tampered, None)
    hash2_recomputed = compute_chained_sha256(event2, hash1_tampered)

    assert hash2 != hash2_recomputed
