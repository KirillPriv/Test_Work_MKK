import pytest
from fastapi import HTTPException

from app.core.security import verify_api_key


@pytest.mark.asyncio
async def test_verify_api_key_accepts_valid_key() -> None:
    assert await verify_api_key("change-me") is None


@pytest.mark.asyncio
async def test_verify_api_key_rejects_invalid_key() -> None:
    with pytest.raises(HTTPException) as exc_info:
        await verify_api_key("wrong-key")

    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_verify_api_key_rejects_missing_key() -> None:
    with pytest.raises(HTTPException) as exc_info:
        await verify_api_key(None)

    assert exc_info.value.status_code == 401

