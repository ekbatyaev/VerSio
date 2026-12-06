import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional
import httpx
from src.settings import settings, logger
from src.backend.ai.errors import LLMResponseParseError, LLMRequestError


_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def web_send_with_retries(func):
    async def wrapper(self, *args, **kwargs):
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                return await func(self, *args, **kwargs)
            except (
                httpx.TimeoutException,
                httpx.HTTPError,
                LLMResponseParseError,
            ) as exc:
                last_error = exc
                logger.warning(
                    "Попытка %d/%d завершилась ошибкой: %s",
                    attempt,
                    self.max_retries,
                    exc,
                )

        raise LLMRequestError(
            f"Превышено количество попыток ({self.max_retries})"
        ) from last_error

    return wrapper


def _extract_json(content: str) -> Any:
    """
    Достаёт JSON из ответа модели, даже если он обёрнут в markdown-разметку
    (```json ... ```) или окружён лишним текстом.
    """
    cleaned = content.strip()

    # Снимаем обрамляющие ```json ... ``` / ``` ... ```
    cleaned = _CODE_FENCE_RE.sub("", cleaned).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Фолбэк: вырезаем содержимое между первой '{' и последней '}'
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = cleaned[start: end + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as e:
            raise LLMResponseParseError(
                f"Не удалось распарсить content как JSON: {content!r}"
            ) from e

    raise LLMResponseParseError(f"Не удалось распарсить content как JSON: {content!r}")


@dataclass
class LLMClient:
    api_key: str = settings.models_api_key
    api_base: str = settings.llm_base_url
    model_name: str = settings.llm_model_name
    max_tokens: int = 32000
    temperature: float = 0.6
    request_timeout: float = settings.llm_timeout
    max_retries: int = 3
    system_prompt: str = ""
    extra_headers: dict = field(default_factory=dict)

    def _headers(self) -> dict:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        headers.update(self.extra_headers)
        return headers

    def _build_payload(
        self,
        user_content: Any,
        guided_json: Optional[dict] = None,
        system_prompt: Optional[str] = None,
        enable_thinking: bool = False,
        temperature: float = None,
    ) -> dict:
        payload = {
            "model": self.model_name,
            "temperature": temperature or self.temperature,
            "max_tokens": self.max_tokens,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        system_prompt
                        if system_prompt is not None
                        else self.system_prompt
                    ),
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            "stream": False,
            "chat_template_kwargs": {"enable_thinking": enable_thinking},
        }
        if guided_json is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "result", "schema": guided_json},
            }
        return payload

    @web_send_with_retries
    async def count_tokens(self, text: str) -> int:
        """Считает токены текста токенизатором модели (llama-server /tokenize)."""
        async with httpx.AsyncClient(timeout=60) as http_client:
            response = await http_client.post(
                f"{self.api_base}/tokenize",
                json={"content": text},
                headers=self._headers(),
            )
            response.raise_for_status()
            return len(response.json()["tokens"])

    @web_send_with_retries
    async def send_request(
            self,
            user_content: Any,
            guided_json: Optional[dict] = None,
            system_prompt: Optional[str] = None,
            enable_thinking: bool = False,
            temperature: float = None,
    ) -> dict:
        """Выполняет один запрос к LLM и возвращает JSON из ответа."""
        payload = self._build_payload(
            user_content,
            guided_json,
            system_prompt,
            enable_thinking,
            temperature,
        )

        async with httpx.AsyncClient(timeout=self.request_timeout) as client:
            response = await client.post(
                f"{self.api_base}/v1/chat/completions",
                json=payload,
                headers=self._headers(),
            )
            response.raise_for_status()
            data = response.json()

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMResponseParseError(
                f"Неожиданная структура ответа: {data}"
            ) from exc

        return _extract_json(content)


main_model_client = LLMClient(api_base=settings.main_model_url,
                              api_key=settings.models_api_key,
                              model_name=settings.main_model_repo,
                              max_tokens=settings.main_model_ctx_size)
sub_model_client = LLMClient(api_base=settings.sub_model_url,
                             api_key=settings.models_api_key,
                             model_name=settings.sub_model_repo,
                             max_tokens=settings.sub_model_ctx_size)

if __name__ == "__main__":

    async def _main() -> None:
        result = await main_model_client.send_request(
            user_content=[
                {"type": "text", "text": "Верни JSON с полем code = 'print(1)'"}
            ],
            guided_json={
                "type": "object",
                "properties": {"code": {"type": "string"}},
                "required": ["code"],
            }
        )
        print(result)

    asyncio.run(_main())
