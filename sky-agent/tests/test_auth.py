import hashlib
import time

import jwt
import pytest
from fastapi import HTTPException

from app.agent.schemas import AgentChatRequest
from app.auth.dependencies import authenticate
from app.persistence.checkpoint import conversation_id


def token(claims, secret="test-key"):
    return jwt.encode(claims, hashlib.sha256(secret.encode()).digest(), algorithm="HS256")


def test_java_key_derivation_and_body_identity_ignored():
    principal = authenticate(token({"userId": 7, "exp": time.time() + 60}), "test-key")
    assert principal.user_id == 7
    assert "user_id" not in AgentChatRequest(message="你好", user_id=8).model_dump()


@pytest.mark.parametrize(
    "claims", [{"userId": 1, "exp": 1}, {"exp": 9999999999}, {"userId": True, "exp": 9999999999}]
)
def test_bad_claims_rejected(claims):
    with pytest.raises(HTTPException):
        authenticate(token(claims), "test-key")


def test_wrong_signature_and_foreign_conversation():
    with pytest.raises(HTTPException):
        authenticate(token({"userId": 1, "exp": time.time() + 60}), "other-key")
    with pytest.raises(ValueError):
        conversation_id(1, conversation_id(2))
