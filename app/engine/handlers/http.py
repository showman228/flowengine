import httpx
from typing import Any
from app.engine.handlers.base import BaseHandler

class HTTPHandlerError(RuntimeError):
    pass

class HTTPHandler(BaseHandler):
    def __init__(
            self, transport: httpx.AsyncBaseTransport
        ) -> None:
        self.transport = transport
    
    async def execute(self, config: dict[str, str]) -> dict[str, Any]:
        request_url, request_method = self._extract_required_fields(config)
        request_headers = config.get("headers")
        # может выпасть None
        request_body = config.get("body")
        request_json = config.get("json")
        query_params = config.get("params")

        try: 
            async with httpx.AsyncClient(transport=self.transport) as c:
                response: httpx.Response = await c.request(
                    method=request_method,
                    url=request_url,
                    headers=request_headers,
                    json=request_json,
                    params=query_params,
                )

        except httpx.RequestError as network_error:
             raise HTTPHandlerError(
                 f"Не удалось выполнить запрос {request_method} {request_url}: {network_error}"
                 ) from network_error

        self._validate_response_status(response)
        response_body = self._parse_body_response(response)

        return {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body": response_body,
        }
        

    def _extract_required_fields(
            self, config: dict[str, Any]
        ) -> tuple[str, str]:

        raw_url: str = config.get("url")
        raw_method: str = config.get("method")

        if not isinstance(raw_method, str) or not raw_method.strip():
            raise ValueError("В config HTTPHandler обязательно непустое строковое поле 'method'")
        if not isinstance(raw_url, str) or not raw_url.strip():
            raise ValueError("В config HTTPHandler обязательно непустое строковое поле 'url'")

        return raw_url.strip().upper(), raw_method.strip().upper()

    def _validate_response_status(
            self, response: httpx.Response
        ) -> None:
        status_code = response.status_code

        if 200 <= status_code < 300:
            return

        elif 400 <= status_code < 500:
            raise HTTPHandlerError(
                f"Ошибка клиента ({status_code}) для {response.url}. "
                "Перепишите запрос и попробуйте отправить его снова."
            )

        elif status_code >= 500:
            raise HTTPHandlerError(
                f"Ошибка сервера ({status_code}) для {response.url}. "
                "Попробуйте повторить запрос на указанный сервис позже."
            )

        raise HTTPHandlerError(
            f"Неожиданный HTTP-статус ({status_code}) для {response.url}."
        )


    def _parse_body_response(self, response: httpx.Response) -> Any:
        if not response.content:
            return None

        try:
            return response.json()
        except ValueError:
            return response.text
        
   