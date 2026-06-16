from __future__ import annotations

from typing import Any

import httpx
from pydantic import BaseModel

from directolog.config import get_settings


class YandexDirectError(RuntimeError):
    pass


class YandexCredentials(BaseModel):
    token: str
    client_login: str | None = None


class YandexDirectClient:
    def __init__(
        self,
        credentials: YandexCredentials,
        base_url: str | None = None,
        timeout: float = 30,
    ) -> None:
        settings = get_settings()
        self.credentials = credentials
        self.base_url = (base_url or settings.yandex_direct_api_url).rstrip("/") + "/"
        self.timeout = timeout

    async def call(self, service: str, method: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.credentials.token}",
            "Accept-Language": "ru",
            "Content-Type": "application/json; charset=utf-8",
        }
        if self.credentials.client_login:
            headers["Client-Login"] = self.credentials.client_login
        payload = {"method": method, "params": params}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(f"{self.base_url}{service}", headers=headers, json=payload)
        if response.status_code >= 400:
            raise YandexDirectError(
                f"Yandex Direct HTTP {response.status_code}: {response.text[:500]}"
            )
        data = response.json()
        if "error" in data:
            raise YandexDirectError(str(data["error"]))
        return data.get("result", data)

    async def campaigns(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("campaigns", method, params)

    async def ad_groups(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("adgroups", method, params)

    async def ads(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("ads", method, params)

    async def keywords(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("keywords", method, params)

    async def bids(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("bids", method, params)

    async def dictionaries(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return await self.call("dictionaries", method, params)
