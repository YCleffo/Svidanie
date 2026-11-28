import hmac
import json
from urllib.parse import urlencode

import pytest

from app.identity.security import validate_init_data


def signed(now: int) -> str:
    fields = {"auth_date": str(now), "user": json.dumps({"id": 123456, "first_name": "Test"})}
    secret = hmac.digest(b"WebAppData", b"test-token", "sha256")
    fields["hash"] = hmac.digest(
        secret, "\n".join(f"{k}={v}" for k, v in sorted(fields.items())).encode(), "sha256"
    ).hex()
    return urlencode(fields)


def test_signed_identity() -> None:
    identity, digest = validate_init_data(signed(1000), "test-token", 1000)
    assert identity.id == 123456
    assert len(digest) == 64


@pytest.mark.parametrize(
    "raw,token,now",
    [
        (signed(1000), "wrong", 1000),
        (signed(1000), "test-token", 1301),
        (signed(1000), "test-token", 900),
        (signed(1000) + "&auth_date=1000", "test-token", 1000),
    ],
)
def test_invalid_identity(raw: str, token: str, now: int) -> None:
    with pytest.raises(ValueError):
        validate_init_data(raw, token, now)
