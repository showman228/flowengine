import httpx
from app.engine.handlers.base import BaseHandler
import json

class HTTPHandler(BaseHandler):
    async def execute(self, config: dict[str, str]) -> json:
        async with httpx.AsyncClient() as c:
            request = await c.request(config["method"], config["url"])
            return request.json()