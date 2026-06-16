from __future__ import annotations

from typing import Any

import httpx

from directolog.config import get_settings


class YandexMetrikaClient:
    def __init__(self, token: str, base_url: str | None = None, timeout: float = 30) -> None:
        settings = get_settings()
        self.token = token
        self.base_url = (base_url or settings.yandex_metrika_api_url).rstrip("/")
        self.timeout = timeout

    async def get_goals(self, counter_id: str) -> dict[str, Any]:
        return await self._get(f"/management/v1/counter/{counter_id}/goals", {})

    async def get_stats(self, params: dict[str, Any]) -> dict[str, Any]:
        return await self._get("/stat/v1/data", params)

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"OAuth {self.token}"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(f"{self.base_url}{path}", headers=headers, params=params)
        response.raise_for_status()
        return response.json()
