import pytest

from app.identity.security import validate_init_data
from tests.helpers import sign_init_data


def test_signed_identity() -> None:
    identity, digest = validate_init_data(sign_init_data(1000), "test-token", 1000)
    assert identity.id == 123456
    assert len(digest) == 64


@pytest.mark.parametrize(
    "raw,token,now",
    [
        (sign_init_data(1000), "wrong", 1000),
        (sign_init_data(1000), "test-token", 1301),
        (sign_init_data(1000), "test-token", 900),
        (sign_init_data(1000) + "&auth_date=1000", "test-token", 1000),
    ],
)
def test_invalid_identity(raw: str, token: str, now: int) -> None:
    with pytest.raises(ValueError):
        validate_init_data(raw, token, now)
