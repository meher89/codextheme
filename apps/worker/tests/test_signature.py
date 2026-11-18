from app.signature import (
    NONCE_HEADER,
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    compute_signature,
    sign_body,
    verify_signature,
)

SECRET = "test-secret-0123456789-0123456789-abcdef"
BODY = '{"jobId":"é"}'.encode()
NOW = 1_700_000_000


def test_signature_matches_typescript_implementation() -> None:
    # Valeur calculée avec node:crypto, comme dans apps/web/server/utils/signature.ts.
    expected = "6044102760c1d1a269563f8169bed7150918a3d88b600927e01e7877f366f562"
    nonce = "11111111-2222-3333-4444-555555555555"
    assert compute_signature(SECRET, str(NOW), nonce, BODY) == expected


def test_signed_body_is_accepted() -> None:
    headers = sign_body(SECRET, BODY, now=NOW)
    assert verify_signature(SECRET, headers, BODY, now=NOW + 10).valid


def test_each_signature_uses_a_new_nonce() -> None:
    assert sign_body(SECRET, BODY)[NONCE_HEADER] != sign_body(SECRET, BODY)[NONCE_HEADER]


def test_rejects_modified_body() -> None:
    headers = sign_body(SECRET, BODY, now=NOW)
    check = verify_signature(SECRET, headers, b'{"jobId":"x"}', now=NOW)
    assert check.reason == "bad_signature"


def test_rejects_wrong_secret() -> None:
    headers = sign_body("another-secret-0123456789-0123456789", BODY, now=NOW)
    assert verify_signature(SECRET, headers, BODY, now=NOW).reason == "bad_signature"


def test_rejects_old_timestamp() -> None:
    headers = sign_body(SECRET, BODY, now=NOW)
    assert verify_signature(SECRET, headers, BODY, now=NOW + 301).reason == "expired"


def test_rejects_missing_headers() -> None:
    headers = sign_body(SECRET, BODY, now=NOW)
    del headers[SIGNATURE_HEADER]
    assert verify_signature(SECRET, headers, BODY, now=NOW).reason == "missing_headers"


def test_rejects_non_numeric_timestamp() -> None:
    headers = {**sign_body(SECRET, BODY, now=NOW), TIMESTAMP_HEADER: "abc"}
    assert verify_signature(SECRET, headers, BODY, now=NOW).reason == "expired"
