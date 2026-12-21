import asyncio

import pytest
from fastapi import HTTPException

from app.core import security


def test_missing_token_is_rejected():
    with pytest.raises(HTTPException) as error:
        asyncio.run(security.get_current_user_id(None))
    assert error.value.status_code == 401


def test_malformed_header_is_rejected():
    with pytest.raises(HTTPException) as error:
        asyncio.run(security.get_current_user_id("NotBearer abc"))
    assert error.value.status_code == 401


def test_invalid_token_is_rejected(monkeypatch):
    monkeypatch.setattr(security, "get_user_from_token", lambda token: None)
    with pytest.raises(HTTPException) as error:
        asyncio.run(security.get_current_user_id("Bearer bad-token"))
    assert error.value.status_code == 401


def test_valid_token_returns_the_user_id(monkeypatch):
    monkeypatch.setattr(security, "get_user_from_token", lambda token: "user-1")
    assert asyncio.run(security.get_current_user_id("Bearer good-token")) == "user-1"