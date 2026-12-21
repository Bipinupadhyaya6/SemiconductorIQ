"""Dedicated entry point behind one HTTPS proxy. Keep ordinary localhost mode unchanged."""
import os
import re
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse, RedirectResponse


class Gateway:
    def __init__(self, app, host):
        self.app = app
        if not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", host):
            raise ValueError("Expected the exact public DNS name")
        self.host = host

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope,receive,send)
        if scope["type"] != "http":
            return await send({"type":"websocket.close","code":1008})
        h = Headers(scope=scope)
        def reject(status):
            return PlainTextResponse("Request rejected",status_code=status)(scope,receive,send)
        if h.getlist("host") != [self.host] or h.getlist("x-forwarded-proto") != ["https"]:
            return await reject(400)
        if scope["method"] not in ("GET","HEAD") and h.getlist("origin") != ["https://"+self.host]:
            return await reject(403)
        if scope["method"] not in ("GET","HEAD","POST","PUT"):
            return await reject(405)
        if scope["path"] in ("/","/console"):
            return await RedirectResponse("/console/",303)(scope,receive,send)
        if not scope["path"].startswith(("/console/","/api/v1/")) and scope["path"] not in ("/health","/docs","/openapi.json","/docs/oauth2-redirect","/review","/monitor","/investigate"):
            return await reject(404)
        if scope["method"] in ("POST","PUT"):
            size=h.get("content-length","")
            limit=16*1024*1024 if scope["path"] in ("/api/v1/batches","/api/v1/review/batch","/api/v1/monitoring/batch") else 65536
            if not re.fullmatch("[0-9]{1,9}",size) or int(size)>limit:
                return await reject(413)
        async def reply(event):
            if event["type"]=="http.response.start":
                event["headers"] += [(b"referrer-policy",b"no-referrer"),(b"strict-transport-security",b"max-age=86400")]
                if scope["path"].startswith("/console/"):
                    event["headers"].append((b"content-security-policy",b"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"))
            await send(event)
        await self.app(dict(scope,scheme="https"),receive,reply)


def create_app():
    from backend.quality_console import create_app as console
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    host=os.environ["SIQ_PUBLIC_HOST"]
    app=console()
    gateway=Gateway(app,host)
    protected=[m for m in app.user_middleware if m.cls is TrustedHostMiddleware]
    if len(protected)!=1:
        raise RuntimeError("Expected Phase 24 host protection.")
    protected[0].kwargs["allowed_hosts"]=[host]
    return gateway
