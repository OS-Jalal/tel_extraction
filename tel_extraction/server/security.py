"""Who may talk to the app: this computer with the run's token, or another device with the password."""

import hmac
import ipaddress
import secrets
import time
from urllib.parse import parse_qs

from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, RedirectResponse

COOKIE = "tel_session"
LOCAL_NAMES = ("127.0.0.1", "localhost", "::1", "[::1]")
HEADERS = (
    (
        b"content-security-policy",
        b"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self';"
        b" object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    ),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"cross-origin-resource-policy", b"same-origin"),
)


def is_ip(name: str) -> bool:
    try:
        ipaddress.ip_address(name.strip("[]"))
    except ValueError:
        return False
    return True


class Guard:
    """Plain ASGI, so that long event streams pass through untouched."""

    def __init__(self, app, *, token: str, password: str | None):
        self.app, self.token, self.password = app, token, password
        self.session = secrets.token_urlsafe(32)
        self.failures: dict[str, list[float]] = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = HTTPConnection(scope)

        async def add_headers(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *HEADERS]
            await send(message)

        response = self.check(scope, request)
        if response:
            return await response(scope, receive, add_headers)
        scope.setdefault("state", {})["guard"] = self
        await self.app(scope, receive, add_headers)

    def check(self, scope, request):
        host = request.headers.get("host", "")
        name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
        # a site that points its own domain at this computer arrives under that domain, so names are refused
        if not (name in LOCAL_NAMES or (self.password and is_ip(name))):
            return JSONResponse({"detail": "نشانی پذیرفته نیست."}, 403)
        if scope["method"] not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            site = request.headers.get("sec-fetch-site")
            if (origin and origin != f"http://{host}") or site in ("cross-site", "same-site"):
                return JSONResponse({"detail": "درخواست از سایت دیگری آمده است."}, 403)
        path = scope["path"]
        query = parse_qs(scope["query_string"].decode("latin-1"))
        if path == "/" and hmac.compare_digest(query.get("token", [""])[0].encode(), self.token.encode()):
            response = RedirectResponse("/", 303)
            self.sign_in(response)
            return response
        protected = path.startswith(("/api/", "/media/")) and path not in ("/api/login", "/api/session")
        if protected and not self.signed_in(request):
            return JSONResponse({"detail": "وارد نشده‌ای."}, 401)
        return None

    def signed_in(self, request) -> bool:
        return hmac.compare_digest(request.cookies.get(COOKIE, "").encode(), self.session.encode())

    def sign_in(self, response) -> None:
        response.set_cookie(COOKIE, self.session, httponly=True, samesite="strict", path="/")

    def try_password(self, client: str, password: str) -> int:
        """204 when right, 401 when wrong, 429 after five wrong tries within a minute."""
        now = time.monotonic()
        recent = [t for t in self.failures.get(client, []) if now - t < 60]
        self.failures[client] = recent
        if len(recent) >= 5:
            return 429
        if self.password and hmac.compare_digest(password.encode(), self.password.encode()):
            return 204
        recent.append(now)
        return 401
