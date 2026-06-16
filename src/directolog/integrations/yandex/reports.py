from __future__ import annotations

from typing import Any

import httpx

from directolog.config import get_settings
from directolog.integrations.yandex.direct import YandexCredentials, YandexDirectError

SKIP_PREFIXES = (
    "ReportName",
    "ReportType",
    "DateRangeType",
    "Total rows",
    "Total:",
)


def parse_tsv_report(text: str) -> list[dict[str, str]]:
    lines = [line.strip("\ufeff") for line in text.splitlines() if line.strip()]
    table_lines: list[str] = []
    for line in lines:
        if line.startswith(SKIP_PREFIXES):
            continue
        if "\t" in line:
            table_lines.append(line)

    if not table_lines:
        return []

    headers = table_lines[0].split("\t")
    rows: list[dict[str, str]] = []
    for line in table_lines[1:]:
        values = line.split("\t")
        if len(values) != len(headers):
            continue
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


class YandexReportsClient:
    def __init__(
        self,
        credentials: YandexCredentials,
        reports_url: str | None = None,
        timeout: float = 120,
    ) -> None:
        settings = get_settings()
        self.credentials = credentials
        self.reports_url = reports_url or settings.yandex_direct_reports_url
        self.timeout = timeout

    async def fetch_report(self, report_definition: dict[str, Any]) -> list[dict[str, str]]:
        headers = {
            "Authorization": f"Bearer {self.credentials.token}",
            "Accept-Language": "ru",
            "Content-Type": "application/json; charset=utf-8",
            "skipReportHeader": "true",
            "skipReportSummary": "true",
        }
        if self.credentials.client_login:
            headers["Client-Login"] = self.credentials.client_login
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(self.reports_url, headers=headers, json=report_definition)
        if response.status_code >= 400:
            raise YandexDirectError(
                f"Yandex Reports HTTP {response.status_code}: {response.text[:500]}"
            )
        return parse_tsv_report(response.text)
