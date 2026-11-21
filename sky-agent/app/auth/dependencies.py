import hashlib

import jwt
from fastapi import Depends, HTTPException, Request

from app.auth.models import Principal
from app.core.config import Settings, get_settings


def authenticate(token: str, secret: str) -> Principal:
    try:
        claims = jwt.decode(
            token,
            hashlib.sha256(secret.encode()).digest(),
            algorithms=["HS256"],
            options={"require": ["exp", "userId"]},
        )
        user_id = claims["userId"]
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("invalid user identity")
        return Principal(user_id=user_id, token=token)
    except (jwt.InvalidTokenError, ValueError, TypeError) as error:
        raise HTTPException(401, "登录已失效，请重新登录") from error


def get_current_principal(
    request: Request, settings: Settings = Depends(get_settings)
) -> Principal:
    token = request.headers.get(settings.java_token_header)
    if not token:
        raise HTTPException(401, "请先登录")
    return authenticate(token, settings.sky_jwt_user_secret_key.get_secret_value())
