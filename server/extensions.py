"""Extensions initialization for Fundi Connect."""

import os

from flask import request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_sqlalchemy import SQLAlchemy
from flask_talisman import Talisman


def visitor_address() -> str | None:
    """The address to count requests by.

    On Render every request reaches the app from Render's own proxy, so counting by the
    connection would put all visitors under one shared limit. Cloudflare, in front of Render,
    sets CF-Connecting-IP and replaces whatever the caller sent under that name. Anywhere else
    the header proves nothing, so it is ignored.
    """
    if os.getenv("RENDER"):
        return request.headers.get("CF-Connecting-IP") or request.remote_addr
    return request.remote_addr


db = SQLAlchemy()
jwt = JWTManager()
cors = CORS()
limiter = Limiter(key_func=visitor_address)
talisman = Talisman()
