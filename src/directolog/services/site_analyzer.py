from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from directolog.schemas.agents import ExtractedPage, SiteAnalysis

PHONE_RE = re.compile(r"(?:\+7|8)\s?\(?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
PRICE_RE = re.compile(r"(?:от\s*)?\d[\d\s]{2,}(?:\s?руб\.?|\s?₽)", re.IGNORECASE)
REGION_HINTS = ("москва", "санкт", "россия", "область", "край", "регион", "город")
FORM_HINTS = ("form", "заяв", "заказ", "консультац", "обратн", "телефон", "email")
CTA_HINTS = ("купить", "заказать", "оставить", "получить", "рассчитать", "позвонить")
UTP_HINTS = ("гарант", "бесплат", "срок", "скид", "опыт", "официаль", "под ключ")


@dataclass(frozen=True)
class CrawlConfig:
    max_pages: int = 30
    max_depth: int = 2
    timeout: float = 10


class SiteAnalyzer:
    def __init__(self, config: CrawlConfig | None = None) -> None:
        self.config = config or CrawlConfig()

    async def analyze(self, start_url: str) -> SiteAnalysis:
        start_url = self._normalize_start_url(start_url)
        pages: list[ExtractedPage] = []
        html_docs: list[tuple[str, str]] = []
        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(start_url, 0)])
        domain = urlparse(start_url).netloc

        async with httpx.AsyncClient(
            timeout=self.config.timeout,
            follow_redirects=True,
            headers={"User-Agent": "DirectologBot/0.1"},
        ) as client:
            while queue and len(visited) < self.config.max_pages:
                url, depth = queue.popleft()
                if url in visited:
                    continue
                visited.add(url)
                try:
                    response = await client.get(url)
                    content_type = response.headers.get("content-type", "")
                    if response.status_code >= 400 or "html" not in content_type:
                        continue
                except httpx.HTTPError:
                    continue

                html = response.text
                html_docs.append((str(response.url), html))
                soup = BeautifulSoup(html, "html.parser")
                pages.append(self._extract_page(str(response.url), soup))

                if depth >= self.config.max_depth:
                    continue
                for href in self._internal_links(str(response.url), soup, domain):
                    if href not in visited and len(visited) + len(queue) < self.config.max_pages:
                        queue.append((href, depth + 1))

        return self._summarize(start_url, pages, html_docs)

    def analyze_html(self, url: str, html: str) -> SiteAnalysis:
        soup = BeautifulSoup(html, "html.parser")
        page = self._extract_page(url, soup)
        return self._summarize(url, [page], [(url, html)])

    def _extract_page(self, url: str, soup: BeautifulSoup) -> ExtractedPage:
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.decompose()
        title = soup.title.string.strip() if soup.title and soup.title.string else None
        headings = [
            self._clean_text(tag.get_text(" ", strip=True))
            for tag in soup.find_all(["h1", "h2", "h3"])
            if self._clean_text(tag.get_text(" ", strip=True))
        ][:20]
        text = self._clean_text(soup.get_text(" ", strip=True))
        return ExtractedPage(url=url, title=title, headings=headings, text_excerpt=text[:3000])

    def _summarize(
        self,
        start_url: str,
        pages: list[ExtractedPage],
        html_docs: list[tuple[str, str]],
    ) -> SiteAnalysis:
        combined = " ".join(page.text_excerpt for page in pages)
        lower = combined.lower()
        landing_pages = [page.url for page in pages[:10]]
        headings = [heading for page in pages for heading in page.headings]

        offers = self._pick_phrases(headings, CTA_HINTS, fallback=headings[:5])
        services = self._pick_service_phrases(headings)
        prices = sorted(set(PRICE_RE.findall(combined)))[:20]
        phones = sorted(set(PHONE_RE.findall(combined)))[:10]
        emails = sorted(set(EMAIL_RE.findall(combined)))[:10]
        regions = sorted(
            {word for word in self._sentences(combined) if self._has_hint(word, REGION_HINTS)}
        )[:10]
        utps = self._pick_phrases(self._sentences(combined), UTP_HINTS)[:10]
        forms = self._extract_forms(html_docs)
        robots_flags = []
        if "noindex" in lower:
            robots_flags.append("noindex detected")
        if "nofollow" in lower:
            robots_flags.append("nofollow detected")

        risks = []
        if not phones and not forms:
            risks.append("No obvious lead form or phone was detected.")
        if not prices:
            risks.append("No prices were detected; ad copy should avoid exact price claims.")
        if not services:
            risks.append("Service categories are weakly detected; media plan may need review.")

        return SiteAnalysis(
            url=start_url,
            title=pages[0].title if pages else None,
            pages=pages,
            offers=offers[:10],
            services=services[:12],
            prices=prices,
            regions=regions,
            forms=forms,
            phones=phones,
            emails=emails,
            utps=utps,
            landing_pages=landing_pages,
            robots_flags=robots_flags,
            risks=risks,
        )

    def _extract_forms(self, html_docs: list[tuple[str, str]]) -> list[str]:
        forms: list[str] = []
        for url, html in html_docs:
            soup = BeautifulSoup(html, "html.parser")
            for form in soup.find_all("form"):
                label = self._clean_text(form.get_text(" ", strip=True))[:120] or "form"
                forms.append(f"{url}: {label}")
            for element in soup.find_all(["button", "a"]):
                text = self._clean_text(element.get_text(" ", strip=True))
                if text and self._has_hint(text, FORM_HINTS):
                    forms.append(f"{url}: {text[:120]}")
        return sorted(set(forms))[:20]

    def _internal_links(self, base_url: str, soup: BeautifulSoup, domain: str) -> list[str]:
        links: list[str] = []
        for tag in soup.find_all("a", href=True):
            href = tag.get("href")
            if not href or href.startswith(("mailto:", "tel:", "javascript:")):
                continue
            absolute = urldefrag(urljoin(base_url, href))[0]
            parsed = urlparse(absolute)
            if parsed.scheme in {"http", "https"} and parsed.netloc == domain:
                links.append(absolute)
        return list(dict.fromkeys(links))

    def _pick_service_phrases(self, headings: list[str]) -> list[str]:
        banned = {"главная", "контакты", "о нас", "акции", "новости"}
        services = []
        for heading in headings:
            cleaned = heading.strip(" .")
            if not cleaned or cleaned.lower() in banned:
                continue
            if 3 <= len(cleaned) <= 120:
                services.append(cleaned)
        return list(dict.fromkeys(services))

    def _pick_phrases(
        self,
        phrases: list[str],
        hints: tuple[str, ...],
        fallback: list[str] | None = None,
    ) -> list[str]:
        picked = [phrase for phrase in phrases if self._has_hint(phrase, hints)]
        if not picked and fallback:
            picked = fallback
        return list(dict.fromkeys(phrase.strip() for phrase in picked if phrase.strip()))

    def _sentences(self, text: str) -> list[str]:
        return [
            item.strip()
            for item in re.split(r"(?<=[.!?])\s+|\s{2,}", text)
            if 10 <= len(item.strip()) <= 180
        ]

    def _has_hint(self, value: str, hints: tuple[str, ...]) -> bool:
        lower = value.lower()
        return any(hint in lower for hint in hints)

    def _normalize_start_url(self, url: str) -> str:
        parsed = urlparse(url)
        if not parsed.scheme:
            return f"https://{url}"
        return url

    def _clean_text(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()
