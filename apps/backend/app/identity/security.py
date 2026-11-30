import hashlib
import hmac
from urllib.parse import parse_qsl

from pydantic import BaseModel, ConfigDict, Field


class TelegramIdentity(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int = Field(strict=True, gt=0, le=2**52 - 1)
    first_name: str = Field(min_length=1, max_length=128)
    username: str | None = Field(default=None, max_length=64)


def validate_init_data(
    raw: str, token: str, now: int, *, max_age: int = 300
) -> tuple[TelegramIdentity, str]:
    pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=32)
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate fields")
    supplied = values.pop("hash", "")
    message = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
    expected = hmac.new(secret, message.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise ValueError("Invalid signature")
    issued = int(values["auth_date"])
    if issued < now - max_age or issued > now + 30:
        raise ValueError("Expired data")
    return TelegramIdentity.model_validate_json(values["user"]), expected
