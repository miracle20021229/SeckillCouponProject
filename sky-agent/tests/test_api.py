import hashlib
import time

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app


def test_chat_auth_confirmation_and_user_scope(system):
    settings = Settings(_env_file=None, sky_jwt_user_secret_key="test-secret")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.agent_runtime = system.runtime
    client = TestClient(app)
    token = jwt.encode(
        {"userId": 1, "exp": time.time() + 60},
        hashlib.sha256(b"test-secret").digest(),
        algorithm="HS256",
    )
    try:
        assert client.post("/agent/chat", json={"message": "你好"}).status_code == 401
        response = client.post(
            "/agent/chat",
            headers={"authentication": token},
            json={"message": "取消订单12345", "user_id": 99},
        )
        assert response.status_code == 200
        pending = response.json()
        assert pending["pending_confirmation"]
        assert token not in response.text
        response = client.post(
            "/agent/chat",
            headers={"authentication": token},
            json={"message": "确认", "conversation_id": pending["conversation_id"]},
        )
        assert response.status_code == 200
        assert system.java.writes == [("cancel", 10)]
    finally:
        app.dependency_overrides.clear()
