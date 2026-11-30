import pytest
from pydantic import ValidationError

from app.identity.privacy import DeleteAccount


def test_delete_requires_explicit_confirmation() -> None:
    assert DeleteAccount(confirm="DELETE").confirm == "DELETE"
    for data in (
        {},
        {"confirm": True},
        {"confirm": "delete"},
        {"confirm": "DELETE", "creator_id": "other"},
    ):
        with pytest.raises(ValidationError):
            DeleteAccount.model_validate(data)
