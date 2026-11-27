
"""ORBITX - Google News RSS Search and Source Fetching Service."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


logger = logging.getLogger("ORBITX.SearchService")


class SearchService:
    """Search Google News RSS, rank sources, and fetch readable pages."""

    RSS_URL = "https://news.google.com/rss/search"

    OFFICIAL_DOMAINS = {
        "python.org",
        "docs.python.org",
        "developer.mozilla.org",
        "docs.github.com",
        "learn.microsoft.com",
        "developers.google.com",
        "docs.oracle.com",
        "ftc.gov",
        "cisa.gov",
        "nist.gov",
    }

    RESEARCH_DOMAINS = {
        "arxiv.org",
        "doi.org",
        "acm.org",
        "ieee.org",
        "nature.com",
        "science.org",
        "springer.com",
        "sciencedirect.com",
        "pubmed.ncbi.nlm.nih.gov",
    }

    LOWER_PRIORITY_DOMAINS = {
        "grokipedia.com",
    }

    def __init__(
        self,
        max_results: int = 5,
        timeout: int = 20,
        session: Any = None,
        max_retries: int = 2,
        retry_delay: float = 1.0,
    ) -> None:
        self.max_results = max_results
        self.timeout = timeout
        self.session = session or requests.Session()
        self.max_retries = max(0, max_retries)
        self.retry_delay = max(0.0, retry_delay)

        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
        }

    @staticmethod
    def _valid_url(url: str) -> bool:
        try:
            parsed = urlparse(url)
            return (
                parsed.scheme in ("http", "https")
                and bool(parsed.netloc)
            )
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _get_domain(url: str) -> str:
        try:
            hostname = (
                (urlparse(url).hostname or "")
                .lower()
                .strip(".")
            )

            if hostname.startswith("www."):
                hostname = hostname[4:]

            return hostname
        except (TypeError, ValueError):
            return ""

    @classmethod
    def _is_google_news_url(cls, url: str) -> bool:
        domain = cls._get_domain(url)
        return (
            domain == "news.google.com"
            or domain.endswith(".news.google.com")
        )

    @staticmethod
    def _matches_domain(domain: str, trusted_domain: str) -> bool:
        return (
            domain == trusted_domain
            or domain.endswith("." + trusted_domain)
        )

    @classmethod
    def _source_priority(cls, url: str) -> int:
        """Ranking heuristic, not a factual trust score."""
        domain = cls._get_domain(url)

        if not domain:
            return 4

        if any(
            cls._matches_domain(domain, item)
            for item in cls.LOWER_PRIORITY_DOMAINS
        ):
            return 4

        if any(
            cls._matches_domain(domain, item)
            for item in cls.OFFICIAL_DOMAINS
        ):
            return 0

        if domain.endswith(".gov"):
            return 0

        if domain.endswith(".edu"):
            return 1

        if any(
            cls._matches_domain(domain, item)
            for item in cls.RESEARCH_DOMAINS
        ):
            return 1

        if domain.startswith(("docs.", "developer.")):
            return 2

        return 3

    def _get_with_retries(self, url: str, **kwargs: Any) -> Any:
        """Send an HTTP request with limited retries."""
        total_attempts = self.max_retries + 1

        for attempt in range(1, total_attempts + 1):
            try:
                return self.session.get(url, **kwargs)

            except requests.RequestException:
                if attempt >= total_attempts:
                    raise

                delay = self.retry_delay * (2 ** (attempt - 1))

                logger.warning(
                    "Request failed. Retrying (%s/%s) in %.1f seconds.",
                    attempt,
                    self.max_retries,
                    delay,
                )

                time.sleep(delay)

        raise requests.RequestException("Request failed.")

    def search(self, query: str) -> Dict[str, Any]:
        """Search Google News RSS and prioritize useful sources."""
        query = str(query).strip()

        if not query:
            raise ValueError("Search query must not be empty.")

        logger.info(
            "Starting Google News RSS search | Query: %s",
            query,
        )

        try:
            response = self._get_with_retries(
                self.RSS_URL,
                params={
                    "q": query,
                    "hl": "en-US",
                    "gl": "US",
                    "ceid": "US:en",
                },
                headers=self.headers,
                timeout=self.timeout,
            )

            response.raise_for_status()

            soup = BeautifulSoup(response.content, "xml")
            items = soup.find_all("item")

            sources = []
            seen_urls = set()

            for item in items:
                title_tag = item.find("title")
                link_tag = item.find("link")
                source_tag = item.find("source")
                description_tag = item.find("description")
                date_tag = item.find("pubDate")

                title = (
                    title_tag.get_text(" ", strip=True)
                    if title_tag
                    else ""
                )

                url = (
                    link_tag.get_text(strip=True)
                    if link_tag
                    else ""
                )

                if not title or not self._valid_url(url):
                    continue

                if url in seen_urls:
                    continue

                seen_urls.add(url)

                publisher = (
                    source_tag.get_text(" ", strip=True)
                    if source_tag
                    else self._get_domain(url)
                )

                publisher_url = (
                    source_tag.get("url", "")
                    if source_tag
                    else ""
                )

                description = ""

                if description_tag:
                    description = BeautifulSoup(
                        description_tag.get_text(),
                        "html.parser",
                    ).get_text(" ", strip=True)

                priority_url = (
                    publisher_url
                    if self._valid_url(publisher_url)
                    else url
                )

                sources.append({
                    "title": title,
                    "url": url,
                    "publisher": publisher,
                    "publisher_url": publisher_url,
                    "snippet": description,
                    "published_at": (
                        date_tag.get_text(strip=True)
                        if date_tag
                        else ""
                    ),
                    "search_status": "found",
                    "fetch_status": "not_attempted",
                    "verified": False,
                    "source_priority": self._source_priority(
                        priority_url
                    ),
                })

            sources.sort(
                key=lambda source: source["source_priority"]
            )

            sources = sources[:self.max_results]

            logger.info(
                "Google News RSS completed | Results: %s",
                len(sources),
            )

            return {
                "status": "completed" if sources else "no_results",
                "query": query,
                "sources": sources,
                "result_count": len(sources),
                "limitations": (
                    []
                    if sources
                    else [
                        "Google News RSS returned no usable results."
                    ]
                ),
            }

        except requests.RequestException as exc:
            logger.exception(
                "Google News RSS request failed | Query: %s",
                query,
            )

            return {
                "status": "error",
                "query": query,
                "sources": [],
                "result_count": 0,
                "fetched_count": 0,
                "failed_fetch_count": 0,
                "rss_only_count": 0,
                "limitations": [
                    "Google News RSS could not be reached.",
                    "Check the network connection.",
                ],
                "error": f"{type(exc).__name__}: {exc}",
            }

        except Exception as exc:
            logger.exception(
                "Unexpected RSS search error | Query: %s",
                query,
            )

            return {
                "status": "error",
                "query": query,
                "sources": [],
                "result_count": 0,
                "fetched_count": 0,
                "failed_fetch_count": 0,
                "rss_only_count": 0,
                "limitations": [
                    "An unexpected error occurred during search."
                ],
                "error": f"{type(exc).__name__}: {exc}",
            }

    def fetch(self, source: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch a publisher page and extract readable text."""
        result = dict(source)

        url = str(result.get("url") or "").strip()

        result.update({
            "fetch_status": "failed",
            "content": "",
            "http_status": None,
            "verified": False,
        })

        if not self._valid_url(url):
            result["fetch_error"] = "Invalid HTTP/HTTPS URL."
            return result

        logger.info("Fetching source | URL: %s", url)

        try:
            response = self._get_with_retries(
                url,
                headers=self.headers,
                timeout=self.timeout,
                allow_redirects=True,
            )

            result["http_status"] = response.status_code
            response.raise_for_status()

            final_url = getattr(response, "url", url)

            # Google News wrapper is not the publisher article.
            if self._is_google_news_url(final_url):
                result["fetch_status"] = "rss_only"
                result["content"] = result.get("snippet", "")
                result["fetch_error"] = (
                    "Google News returned an intermediate page; "
                    "the original publisher article was not fetched."
                )
                return result

            content_type = response.headers.get(
                "Content-Type",
                "",
            )

            if "text/html" not in content_type.lower():
                result["fetch_error"] = (
                    "The URL did not return an HTML page."
                )
                return result

            response.encoding = response.apparent_encoding

            page = BeautifulSoup(
                response.text,
                "html.parser",
            )

            for element in page([
                "script",
                "style",
                "nav",
                "footer",
                "header",
                "noscript",
                "svg",
            ]):
                element.decompose()

            page_title = (
                page.title.get_text(" ", strip=True)
                if page.title
                else ""
            )

            text = page.get_text(" ", strip=True)

            if not text:
                result["fetch_status"] = "empty"
                result["fetch_error"] = (
                    "No readable page text was extracted."
                )
                return result

            if self._valid_url(final_url):
                result["url"] = final_url
                result["publisher_domain"] = self._get_domain(
                    final_url
                )

            # Preserve the original RSS headline and publisher.
            result.update({
                "title": result.get("title") or page_title,
                "content": text[:12000],
                "fetch_status": "fetched",
                "verified": False,
            })

            logger.info(
                "Page fetched | URL: %s | Characters: %s",
                result["url"],
                len(text),
            )

        except requests.RequestException as exc:
            result["fetch_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

            logger.warning(
                "Page fetch failed | URL: %s | Error: %s",
                url,
                exc,
            )

        except Exception as exc:
            result["fetch_error"] = (
                f"{type(exc).__name__}: {exc}"
            )

            logger.exception(
                "Unexpected page fetching error | URL: %s",
                url,
            )

        return result

    def search_and_fetch(self, query: str) -> Dict[str, Any]:
        """Search, prioritize results, and fetch returned sources."""
        logger.info(
            "Starting search_and_fetch | Query: %s",
            query,
        )

        search_result = self.search(query)

        if search_result["status"] != "completed":
            logger.error(
                "Search did not complete | Error: %s",
                search_result.get("error"),
            )

            return {
                **search_result,
                "fetched_count": 0,
                "failed_fetch_count": 0,
                "rss_only_count": 0,
            }

        fetched = [
            self.fetch(source)
            for source in search_result["sources"]
        ]

        fetched_count = sum(
            source["fetch_status"] == "fetched"
            for source in fetched
        )

        rss_only_count = sum(
            source["fetch_status"] == "rss_only"
            for source in fetched
        )

        failed_count = len(fetched) - fetched_count

        logger.info(
            "Search and fetch completed | Found: %s | "
            "Fetched: %s | RSS only: %s | Failed: %s",
            len(fetched),
            fetched_count,
            rss_only_count,
            failed_count,
        )

        return {
            **search_result,
            "sources": fetched,
            "fetched_count": fetched_count,
            "failed_fetch_count": failed_count,
            "rss_only_count": rss_only_count,
            "limitations": search_result["limitations"] + [
                "Google News RSS focuses on news and published articles.",
                "Some Google News links may not redirect to publisher pages.",
                "RSS-only results contain metadata and snippets, not full articles.",
                "Fetching a page does not independently verify its claims.",
                "Source priority is a ranking heuristic, not proof of reliability.",
            ],
        }
